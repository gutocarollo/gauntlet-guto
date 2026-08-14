"""Run-scoped verbatim request inbox with an immutable first anchor."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any

from .binding import RunBinding
from .contracts import canonical_json
from .store import UnsafeManagedPathError, ensure_managed_path


class UnsafeLedgerPathError(ValueError):
    """Raised when a ledger path can escape through a symlink."""


def _assert_ledger_path(root: Path, path: Path) -> Path:
    """Apply the shared path guard while preserving the ledger error boundary."""

    try:
        return ensure_managed_path(root, path)
    except UnsafeManagedPathError as exc:
        raise UnsafeLedgerPathError(str(exc)) from exc


def _read_text(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
        return handle.read()


@dataclass(frozen=True, slots=True)
class RequestRecord:
    seq: int
    kind: str
    text: str


_DECISION_RE = re.compile(
    r"(?im)^\s*(D\d+)\s*(?:[-—:]\s*|\s+)(\S.*)$"
)
MAX_DECISIONS_IN_CONTEXT = 24
MAX_DECISION_CHARS = 320


@dataclass(frozen=True, slots=True)
class DecisionRecord:
    """Latest explicit D[n] choice derived from the durable verbatim inbox."""

    id: str
    choice: str
    source_seq: int
    source_sha256: str

    def compact_line(self) -> str:
        choice = self.choice.strip()
        if len(choice) > MAX_DECISION_CHARS:
            choice = choice[: MAX_DECISION_CHARS - 1].rstrip() + "…"
        return f"{self.id}: {choice} [request:{self.source_seq}]"


class CaptureReceiptStatus(str, Enum):
    """Durable state of one explicit prompt-capture window."""

    CAPTURED = "captured"
    FAILED = "failed"
    CLOSED = "closed"


@dataclass(frozen=True, slots=True)
class CaptureReceipt:
    """Integrity receipt for the exact ledger prefix observed by a hook."""

    binding: RunBinding
    status: CaptureReceiptStatus
    captured_count: int
    anchor_sha256: str | None
    ledger_sha256: str
    error_code: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "binding": self.binding.to_dict(),
            "status": self.status.value,
            "captured_count": self.captured_count,
            "anchor_sha256": self.anchor_sha256,
            "ledger_sha256": self.ledger_sha256,
            "error_code": self.error_code,
        }

    @classmethod
    def from_dict(cls, value: Any) -> CaptureReceipt:
        if not isinstance(value, dict):
            raise ValueError("capture receipt must be a JSON object")
        binding_value = value.get("binding")
        if not isinstance(binding_value, dict):
            raise ValueError("capture receipt binding must be a JSON object")
        captured_count = value.get("captured_count")
        if (
            isinstance(captured_count, bool)
            or not isinstance(captured_count, int)
            or captured_count < 0
        ):
            raise ValueError("capture receipt captured_count must be non-negative")
        anchor_sha256 = value.get("anchor_sha256")
        if anchor_sha256 is not None and not isinstance(anchor_sha256, str):
            raise ValueError("capture receipt anchor_sha256 must be a string or null")
        ledger_sha256 = value.get("ledger_sha256")
        if not isinstance(ledger_sha256, str):
            raise ValueError("capture receipt ledger_sha256 must be a string")
        error_code = value.get("error_code")
        if error_code is not None and not isinstance(error_code, str):
            raise ValueError("capture receipt error_code must be a string or null")
        status_value = value.get("status")
        if not isinstance(status_value, str):
            raise ValueError("capture receipt status must be a string")
        try:
            binding = RunBinding(**binding_value)
            status = CaptureReceiptStatus(status_value)
        except (TypeError, ValueError) as exc:
            raise ValueError("capture receipt contains an invalid binding or status") from exc
        return cls(
            binding=binding,
            status=status,
            captured_count=captured_count,
            anchor_sha256=anchor_sha256,
            ledger_sha256=ledger_sha256,
            error_code=error_code,
        )


def _records_digest(records: tuple[RequestRecord, ...]) -> str:
    payload = [
        {"seq": record.seq, "kind": record.kind, "text": record.text}
        for record in records
    ]
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def _text_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RequestLedger:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    def _directory(self, binding: RunBinding) -> Path:
        return _assert_ledger_path(self.root, binding.scoped_path(self.root))

    def _managed_path(self, path: Path) -> Path:
        return _assert_ledger_path(self.root, path)

    def _ensure_binding(self, binding: RunBinding) -> Path:
        directory = self._directory(binding)
        directory.mkdir(parents=True, exist_ok=True)
        directory = self._directory(binding)
        binding_path = self._managed_path(directory / "binding.json")
        if binding_path.exists():
            if json.loads(_read_text(binding_path)) != binding.to_dict():
                raise ValueError("binding key collision")
        else:
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            flags |= getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(binding_path, flags, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(canonical_json(binding.to_dict()) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
        return directory

    def _atomic_json(self, path: Path, value: Any) -> None:
        path = self._managed_path(path)
        parent = self._managed_path(path.parent)
        parent.mkdir(parents=True, exist_ok=True)
        parent = self._managed_path(parent)
        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=parent
        )
        temporary = self._managed_path(Path(temporary_name))
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(canonical_json(value) + "\n")
                handle.flush()
                os.fsync(handle.fileno())
            self._managed_path(temporary)
            self._managed_path(path)
            os.replace(temporary, path)
            directory = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            self._managed_path(temporary)
            temporary.unlink(missing_ok=True)

    def capture(self, binding: RunBinding, text: str) -> RequestRecord:
        if not text:
            raise ValueError("request text must not be empty")
        directory = self._ensure_binding(binding)

        existing = self.records(binding)
        kind = "anchor" if not existing else "amendment"
        if kind == "anchor":
            anchor_path = self._managed_path(directory / "anchor.txt")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
            flags |= getattr(os, "O_NOFOLLOW", 0)
            descriptor = os.open(anchor_path, flags, 0o600)
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                handle.write(text)
                handle.flush()
                os.fsync(handle.fileno())

        record = RequestRecord(seq=len(existing) + 1, kind=kind, text=text)
        payload = canonical_json(
            {"seq": record.seq, "kind": record.kind, "text": record.text}
        )
        inbox_path = self._managed_path(directory / "inbox.jsonl")
        flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT
        flags |= getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(inbox_path, flags, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
            handle.write(payload + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        return record

    def mark_receipt(
        self,
        binding: RunBinding,
        status: CaptureReceiptStatus,
        *,
        error_code: str | None = None,
    ) -> CaptureReceipt:
        """Persist a crash-detectable receipt for the current exact ledger prefix."""

        directory = self._ensure_binding(binding)
        records = self.records(binding)
        if status is CaptureReceiptStatus.CAPTURED and not records:
            raise ValueError("captured receipt requires at least one request record")
        if status is CaptureReceiptStatus.FAILED:
            if not error_code:
                raise ValueError("failed receipt requires an error_code")
        elif error_code is not None:
            raise ValueError("only a failed receipt may contain error_code")
        receipt = CaptureReceipt(
            binding=binding,
            status=status,
            captured_count=len(records),
            anchor_sha256=_text_digest(records[0].text) if records else None,
            ledger_sha256=_records_digest(records),
            error_code=error_code,
        )
        self._atomic_json(directory / "capture-receipt.json", receipt.to_dict())
        return receipt

    def receipt(self, binding: RunBinding) -> CaptureReceipt | None:
        path = self._managed_path(
            self._directory(binding) / "capture-receipt.json"
        )
        if not path.is_file():
            return None
        receipt = CaptureReceipt.from_dict(json.loads(_read_text(path)))
        if receipt.binding != binding:
            raise ValueError("capture receipt binding mismatch")
        return receipt

    def verify_receipt(
        self,
        binding: RunBinding,
        *,
        allowed_statuses: frozenset[CaptureReceiptStatus],
    ) -> CaptureReceipt:
        """Fail closed when the receipt and durable inbox are not the same prefix."""

        receipt = self.receipt(binding)
        if receipt is None:
            raise ValueError("capture receipt is absent")
        if receipt.status not in allowed_statuses:
            raise ValueError(f"capture receipt is {receipt.status.value}")
        records = self.records(binding)
        expected_anchor = _text_digest(records[0].text) if records else None
        if (
            receipt.captured_count != len(records)
            or receipt.anchor_sha256 != expected_anchor
            or receipt.ledger_sha256 != _records_digest(records)
        ):
            raise ValueError("capture receipt does not match the durable request inbox")
        return receipt

    def anchor(self, binding: RunBinding) -> str | None:
        path = self._managed_path(self._directory(binding) / "anchor.txt")
        return _read_text(path) if path.is_file() else None

    def records(self, binding: RunBinding) -> tuple[RequestRecord, ...]:
        path = self._managed_path(self._directory(binding) / "inbox.jsonl")
        if not path.is_file():
            return ()
        records: list[RequestRecord] = []
        for expected, line in enumerate(_read_text(path).splitlines(), start=1):
            value = json.loads(line)
            if value["seq"] != expected:
                raise ValueError(f"request inbox sequence gap at {expected}")
            records.append(RequestRecord(**value))
        return tuple(records)

    def decisions(self, binding: RunBinding) -> tuple[DecisionRecord, ...]:
        """Return the latest value of each explicit D[n] decision.

        The verbatim inbox remains authoritative. This compact view is rebuilt
        deterministically, so it cannot drift into a second source of truth.
        """

        latest: dict[str, DecisionRecord] = {}
        for record in self.records(binding):
            for match in _DECISION_RE.finditer(record.text):
                decision_id = match.group(1).upper()
                latest[decision_id] = DecisionRecord(
                    id=decision_id,
                    choice=match.group(2).strip(),
                    source_seq=record.seq,
                    source_sha256=_text_digest(record.text),
                )
        ordered = sorted(latest.values(), key=lambda item: item.source_seq)
        return tuple(ordered[-MAX_DECISIONS_IN_CONTEXT:])


__all__ = [
    "CaptureReceipt",
    "CaptureReceiptStatus",
    "DecisionRecord",
    "RequestLedger",
    "RequestRecord",
    "UnsafeLedgerPathError",
]
