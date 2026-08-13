"""Atomic per-run persistence without a global active-run singleton."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import shutil
import tempfile
from typing import BinaryIO, Iterator

from .contracts import RunContract, RunState, RunStatus, validate_identifier
from .events import (
    CrossRunEventError,
    CrossSessionEventError,
    Event,
    EventCollisionError,
    EventGapError,
)


class StoreError(RuntimeError):
    """Base class for run-store failures."""


class RunAlreadyExistsError(StoreError):
    """Raised when creation would replace an existing run."""


class RunNotFoundError(StoreError):
    """Raised when a run directory does not exist."""


class StateIdentityError(StoreError):
    """Raised when state is written into a different run identity."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_time(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _fsync_directory(path: Path) -> None:
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_new(path: Path, content: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())


def _atomic_write(path: Path, content: bytes) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        _fsync_directory(path.parent)
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def _exclusive_lock(path: Path) -> Iterator[BinaryIO]:
    with path.open("a+b") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        try:
            yield handle
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


class RunStore:
    """Persist independent run directories beneath one configured root."""

    CONTRACT_FILE = "contract.json"
    STATE_FILE = "state.json"
    EVENTS_FILE = "events.jsonl"
    EVENTS_LOCK_FILE = ".events.lock"

    def __init__(
        self,
        root: str | Path,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.root = Path(root)
        self._clock = clock or _utc_now

    def _run_dir(self, run_id: str) -> Path:
        validate_identifier(run_id, field_name="run_id")
        return self.root / run_id

    def run_dir(self, run_id: str) -> Path:
        """Return a safe per-run path without creating it."""

        return self._run_dir(run_id)

    def _require_run_dir(self, run_id: str) -> Path:
        run_dir = self._run_dir(run_id)
        if not run_dir.is_dir():
            raise RunNotFoundError(f"run does not exist: {run_id}")
        return run_dir

    def create_draft(self, contract: RunContract) -> RunState:
        """Create all initial files off-path, then publish one run directory."""

        if not isinstance(contract, RunContract):
            raise TypeError("contract must be a RunContract")
        self.root.mkdir(parents=True, exist_ok=True)
        final_dir = self._run_dir(contract.run_id)
        if final_dir.exists():
            raise RunAlreadyExistsError(f"run already exists: {contract.run_id}")

        timestamp = _format_time(self._clock())
        state = RunState(
            run_id=contract.run_id,
            session_id=contract.session_id,
            status=RunStatus.DRAFT,
            contract_hash=contract.contract_hash,
            contract_version=contract.version,
            created_at=timestamp,
            updated_at=timestamp,
        )
        staging_dir = Path(
            tempfile.mkdtemp(prefix=f".{contract.run_id}.", suffix=".tmp", dir=self.root)
        )
        try:
            _write_new(
                staging_dir / self.CONTRACT_FILE,
                (contract.canonical_json() + "\n").encode("utf-8"),
            )
            _write_new(
                staging_dir / self.STATE_FILE,
                (state.canonical_json() + "\n").encode("utf-8"),
            )
            _write_new(staging_dir / self.EVENTS_FILE, b"")
            _write_new(staging_dir / self.EVENTS_LOCK_FILE, b"")
            _fsync_directory(staging_dir)
            try:
                os.rename(staging_dir, final_dir)
            except OSError as exc:
                if final_dir.exists():
                    raise RunAlreadyExistsError(
                        f"run already exists: {contract.run_id}"
                    ) from exc
                raise
            _fsync_directory(self.root)
        finally:
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
        return state

    def list_run_ids(self) -> tuple[str, ...]:
        if not self.root.is_dir():
            return ()
        return tuple(
            sorted(
                child.name
                for child in self.root.iterdir()
                if child.is_dir()
                and not child.name.startswith(".")
                and (child / self.CONTRACT_FILE).is_file()
                and (child / self.STATE_FILE).is_file()
            )
        )

    def load_contract(self, run_id: str) -> RunContract:
        run_dir = self._require_run_dir(run_id)
        return RunContract.from_json((run_dir / self.CONTRACT_FILE).read_bytes())

    def load_state(self, run_id: str) -> RunState:
        run_dir = self._require_run_dir(run_id)
        state = RunState.from_json((run_dir / self.STATE_FILE).read_bytes())
        if state.run_id != run_id:
            raise StateIdentityError(
                f"state belongs to run {state.run_id!r}, not requested run {run_id!r}"
            )
        return state

    def save_state(self, state: RunState) -> None:
        """Atomically replace one run's state after identity/hash validation."""

        if not isinstance(state, RunState):
            raise TypeError("state must be a RunState")
        run_dir = self._require_run_dir(state.run_id)
        current = self.load_state(state.run_id)
        contract = self.load_contract(state.run_id)
        if state.session_id != current.session_id:
            raise StateIdentityError("state session_id does not match the persisted run")
        if (
            state.contract_hash != contract.contract_hash
            or state.contract_version != contract.version
        ):
            raise StateIdentityError("state contract identity does not match contract.json")
        _atomic_write(
            run_dir / self.STATE_FILE,
            (state.canonical_json() + "\n").encode("utf-8"),
        )

    def _read_events_unlocked(self, run_id: str, session_id: str) -> tuple[Event, ...]:
        events_path = self._require_run_dir(run_id) / self.EVENTS_FILE
        events: list[Event] = []
        expected_seq = 1
        for line_number, raw_line in enumerate(events_path.read_bytes().splitlines(), start=1):
            if not raw_line.strip():
                continue
            event = Event.from_json(raw_line)
            if event.run_id != run_id:
                raise CrossRunEventError(
                    f"event line {line_number} belongs to run {event.run_id!r}"
                )
            if event.session_id != session_id:
                raise CrossSessionEventError(
                    f"event line {line_number} belongs to session {event.session_id!r}"
                )
            if event.seq < expected_seq:
                raise EventCollisionError(
                    f"event line {line_number} collides at seq {event.seq}; expected {expected_seq}"
                )
            if event.seq > expected_seq:
                raise EventGapError(
                    f"event line {line_number} has seq {event.seq}; expected {expected_seq}"
                )
            events.append(event)
            expected_seq += 1
        return tuple(events)

    def read_events(self, run_id: str) -> tuple[Event, ...]:
        state = self.load_state(run_id)
        return self._read_events_unlocked(run_id, state.session_id)

    def append_event(self, event: Event, *, run_id: str | None = None) -> Event:
        """Validate identity and sequence before atomically replacing events.jsonl."""

        if not isinstance(event, Event):
            raise TypeError("event must be an Event")
        target_run_id = run_id or event.run_id
        run_dir = self._require_run_dir(target_run_id)
        state = self.load_state(target_run_id)
        if event.run_id != target_run_id:
            raise CrossRunEventError(
                f"event run {event.run_id!r} does not match target run {target_run_id!r}"
            )
        if event.session_id != state.session_id:
            raise CrossSessionEventError(
                f"event session {event.session_id!r} does not match run session {state.session_id!r}"
            )

        lock_path = run_dir / self.EVENTS_LOCK_FILE
        with _exclusive_lock(lock_path):
            existing = self._read_events_unlocked(target_run_id, state.session_id)
            expected_seq = existing[-1].seq + 1 if existing else 1
            if event.seq < expected_seq:
                raise EventCollisionError(
                    f"event seq {event.seq} collides; next sequence is {expected_seq}"
                )
            if event.seq > expected_seq:
                raise EventGapError(
                    f"event seq {event.seq} creates a gap; next sequence is {expected_seq}"
                )
            events_path = run_dir / self.EVENTS_FILE
            content = events_path.read_bytes()
            if content and not content.endswith(b"\n"):
                content += b"\n"
            content += (event.canonical_json() + "\n").encode("utf-8")
            _atomic_write(events_path, content)
        return event
