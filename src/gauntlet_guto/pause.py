"""Durable, provider-neutral pauses that expire without resuming a run."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any

from .contracts import canonical_json, validate_identifier
from .store import ensure_managed_path


DEFAULT_PAUSE_DURATION = timedelta(hours=24)
_DURATION_PATTERN = re.compile(r"^(?P<value>[0-9]+(?:\.[0-9]+)?)(?P<unit>[smhd])$")
_DURATION_SECONDS = {"s": 1, "m": 60, "h": 3_600, "d": 86_400}


class PauseStatus(str, Enum):
    ACTIVE = "ACTIVE"
    EXPIRED = "EXPIRED"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(value: datetime | str, *, field_name: str) -> datetime:
    if isinstance(value, str):
        candidate = value.strip()
        if candidate.endswith("Z"):
            candidate = candidate[:-1] + "+00:00"
        try:
            value = datetime.fromisoformat(candidate)
        except ValueError as exc:
            raise ValueError(f"{field_name} must be an ISO-8601 datetime") from exc
    if not isinstance(value, datetime):
        raise TypeError(f"{field_name} must be a datetime or ISO-8601 string")
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} must be timezone-aware")
    return value.astimezone(timezone.utc)


def _format_utc(value: datetime) -> str:
    return _as_utc(value, field_name="datetime").isoformat().replace("+00:00", "Z")


def _as_duration(value: timedelta | str) -> timedelta:
    if isinstance(value, str):
        match = _DURATION_PATTERN.fullmatch(value.strip().lower())
        if match is None:
            raise ValueError("duration must use a simple value such as 30m, 24h, or 2d")
        seconds = float(match.group("value")) * _DURATION_SECONDS[match.group("unit")]
        value = timedelta(seconds=seconds)
    if not isinstance(value, timedelta):
        raise TypeError("duration must be a timedelta or a simple duration string")
    if value <= timedelta(0):
        raise ValueError("duration must be positive")
    return value


@dataclass(frozen=True, slots=True)
class PauseRecord:
    """One explicit pause; its status is always derived from the current time."""

    run_id: str
    paused_at: datetime
    resume_after: datetime
    reason: str

    def __post_init__(self) -> None:
        validate_identifier(self.run_id, field_name="pause.run_id")
        paused_at = _as_utc(self.paused_at, field_name="pause.paused_at")
        resume_after = _as_utc(self.resume_after, field_name="pause.resume_after")
        if resume_after <= paused_at:
            raise ValueError("pause.resume_after must be later than pause.paused_at")
        if not isinstance(self.reason, str) or not self.reason.strip():
            raise ValueError("pause.reason must be a non-empty string")
        object.__setattr__(self, "paused_at", paused_at)
        object.__setattr__(self, "resume_after", resume_after)
        object.__setattr__(self, "reason", self.reason.strip())

    @property
    def status(self) -> PauseStatus:
        return self.status_at(_utc_now())

    def status_at(self, now: datetime | str) -> PauseStatus:
        current = _as_utc(now, field_name="now")
        if current >= self.resume_after:
            return PauseStatus.EXPIRED
        return PauseStatus.ACTIVE

    def storage_dict(self) -> dict[str, str]:
        """Return only durable facts; derived status is intentionally excluded."""

        return {
            "run_id": self.run_id,
            "paused_at": _format_utc(self.paused_at),
            "resume_after": _format_utc(self.resume_after),
            "reason": self.reason,
        }

    def to_dict(self, *, now: datetime | str | None = None) -> dict[str, str]:
        current = _utc_now() if now is None else _as_utc(now, field_name="now")
        return {**self.storage_dict(), "status": self.status_at(current).value}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> PauseRecord:
        return cls(
            run_id=value["run_id"],
            paused_at=value["paused_at"],
            resume_after=value["resume_after"],
            reason=value["reason"],
        )


class PauseStore:
    """Persist one pause marker inside one already-existing run directory."""

    PAUSE_FILE = "pause.json"

    def __init__(
        self,
        run_dir: str | Path,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.run_dir = Path(run_dir)
        self._clock = clock or _utc_now

    def _require_run(self, run_id: str) -> Path:
        validate_identifier(run_id, field_name="pause.run_id")
        root = ensure_managed_path(self.run_dir, self.run_dir)
        if not root.is_dir():
            raise FileNotFoundError(f"run directory does not exist: {root}")
        if root.name != run_id:
            raise ValueError(f"pause store is bound to {root.name}, not {run_id}")
        return root

    def _path(self, run_id: str) -> Path:
        root = self._require_run(run_id)
        return ensure_managed_path(root, root / self.PAUSE_FILE)

    def pause(
        self,
        run_id: str,
        *,
        reason: str,
        duration: timedelta | str | None = None,
        resume_after: datetime | str | None = None,
    ) -> PauseRecord:
        paused_at = _as_utc(self._clock(), field_name="clock")
        if duration is not None and resume_after is not None:
            raise ValueError("provide duration or resume_after, not both")
        if resume_after is None:
            delay = DEFAULT_PAUSE_DURATION if duration is None else _as_duration(duration)
            effective_resume_after = paused_at + delay
        else:
            effective_resume_after = _as_utc(resume_after, field_name="resume_after")
        record = PauseRecord(
            run_id=run_id,
            paused_at=paused_at,
            resume_after=effective_resume_after,
            reason=reason,
        )
        self._atomic_write(self._path(run_id), canonical_json(record.storage_dict()) + "\n")
        return record

    def load(self, run_id: str) -> PauseRecord | None:
        path = self._path(run_id)
        if not path.exists():
            return None
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
            value = json.load(handle)
        if not isinstance(value, dict):
            raise ValueError("pause.json must contain a JSON object")
        record = PauseRecord.from_dict(value)
        if record.run_id != run_id:
            raise ValueError(f"pause record belongs to {record.run_id}, not {run_id}")
        return record

    def status(self, run_id: str) -> PauseStatus | None:
        record = self.load(run_id)
        if record is None:
            return None
        return record.status_at(self._clock())

    def resume(self, run_id: str) -> PauseRecord | None:
        """Explicitly clear a pause, including one whose deadline has expired."""

        record = self.load(run_id)
        if record is None:
            return None
        path = self._path(run_id)
        path.unlink()
        self._fsync_directory(self.run_dir)
        return record

    def _atomic_write(self, path: Path, content: str) -> None:
        root = self._require_run(self.run_dir.name)
        path = ensure_managed_path(root, path)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=root
        )
        temporary = ensure_managed_path(root, Path(temporary_name))
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            ensure_managed_path(root, path)
            os.replace(temporary, path)
            self._fsync_directory(root)
        finally:
            ensure_managed_path(root, temporary).unlink(missing_ok=True)

    @staticmethod
    def _fsync_directory(path: Path) -> None:
        flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
