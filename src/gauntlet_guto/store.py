"""Atomic per-run persistence without a global active-run singleton."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timezone
import fcntl
import os
from pathlib import Path
import shutil
import stat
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


class ContractApprovalError(StoreError):
    """Raised when execution state lacks proof of the exact contract approval."""


class UnsafeManagedPathError(StoreError):
    """Raised when a managed path can escape through a symlink."""


def _absolute(path: Path) -> Path:
    return Path(os.path.abspath(os.fspath(path)))


def ensure_managed_path(root: Path, path: Path) -> Path:
    """Reject lexical/canonical escapes and every existing symlink component."""

    absolute_root = _absolute(root)
    absolute_path = _absolute(path)
    try:
        absolute_path.relative_to(absolute_root)
    except ValueError as exc:
        raise UnsafeManagedPathError(
            f"managed path is outside store root: {absolute_path}"
        ) from exc

    for component in (*reversed(absolute_path.parents), absolute_path):
        try:
            mode = component.lstat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode):
            raise UnsafeManagedPathError(
                f"symlink is not allowed in managed path: {component}"
            )

    canonical_root = absolute_root.resolve(strict=False)
    canonical_path = absolute_path.resolve(strict=False)
    try:
        canonical_path.relative_to(canonical_root)
    except ValueError as exc:
        raise UnsafeManagedPathError(
            f"canonical managed path is outside store root: {canonical_path}"
        ) from exc
    return path


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _format_time(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("clock must return a timezone-aware datetime")
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _fsync_directory(path: Path) -> None:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _write_new(path: Path, content: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())


def _read_bytes(path: Path) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as handle:
        return handle.read()


def _atomic_write(root: Path, path: Path, content: bytes) -> None:
    path = ensure_managed_path(root, path)
    parent = ensure_managed_path(root, path.parent)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=parent
    )
    temporary = ensure_managed_path(root, Path(temporary_name))
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        ensure_managed_path(root, temporary)
        ensure_managed_path(root, path)
        os.replace(temporary, path)
        _fsync_directory(ensure_managed_path(root, parent))
    finally:
        ensure_managed_path(root, temporary)
        temporary.unlink(missing_ok=True)


@contextmanager
def _exclusive_lock(path: Path) -> Iterator[BinaryIO]:
    flags = os.O_RDWR | os.O_APPEND | os.O_CREAT
    flags |= getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, "a+b") as handle:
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
        return ensure_managed_path(self.root, self.root / run_id)

    def _managed_path(self, path: Path) -> Path:
        return ensure_managed_path(self.root, path)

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
        self._managed_path(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        self._managed_path(self.root)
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
        self._managed_path(staging_dir)
        try:
            _write_new(
                self._managed_path(staging_dir / self.CONTRACT_FILE),
                (contract.canonical_json() + "\n").encode("utf-8"),
            )
            _write_new(
                self._managed_path(staging_dir / self.STATE_FILE),
                (state.canonical_json() + "\n").encode("utf-8"),
            )
            _write_new(self._managed_path(staging_dir / self.EVENTS_FILE), b"")
            _write_new(self._managed_path(staging_dir / self.EVENTS_LOCK_FILE), b"")
            self._managed_path(staging_dir)
            _fsync_directory(staging_dir)
            try:
                self._managed_path(final_dir)
                os.rename(staging_dir, final_dir)
            except OSError as exc:
                if final_dir.exists():
                    raise RunAlreadyExistsError(
                        f"run already exists: {contract.run_id}"
                    ) from exc
                raise
            _fsync_directory(self._managed_path(self.root))
        finally:
            self._managed_path(staging_dir)
            if staging_dir.exists():
                if not staging_dir.is_dir():
                    raise UnsafeManagedPathError(
                        f"staging path is not a directory: {staging_dir}"
                    )
                shutil.rmtree(staging_dir)
        return state

    def list_run_ids(self) -> tuple[str, ...]:
        self._managed_path(self.root)
        if not self.root.is_dir():
            return ()
        return tuple(
            sorted(
                child.name
                for child in self.root.iterdir()
                if self._managed_path(child).is_dir()
                and not child.name.startswith(".")
                and self._managed_path(child / self.CONTRACT_FILE).is_file()
                and self._managed_path(child / self.STATE_FILE).is_file()
            )
        )

    def load_contract(self, run_id: str) -> RunContract:
        run_dir = self._require_run_dir(run_id)
        path = self._managed_path(run_dir / self.CONTRACT_FILE)
        return RunContract.from_json(_read_bytes(path))

    def load_state(self, run_id: str) -> RunState:
        run_dir = self._require_run_dir(run_id)
        path = self._managed_path(run_dir / self.STATE_FILE)
        state = RunState.from_json(_read_bytes(path))
        if state.run_id != run_id:
            raise StateIdentityError(
                f"state belongs to run {state.run_id!r}, not requested run {run_id!r}"
            )
        return state

    def save_state(self, state: RunState) -> None:
        """Persist an existing lifecycle without minting a new approval."""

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
        current_approval = (
            current.approved_hash,
            current.approved_version,
            current.approved_at,
        )
        next_approval = (
            state.approved_hash,
            state.approved_version,
            state.approved_at,
        )
        approval_was_revoked = (
            state.status is RunStatus.DRAFT
            and next_approval == (None, None, None)
        )
        if next_approval != current_approval and not approval_was_revoked:
            raise ContractApprovalError(
                "save_state cannot create or replace an approval; use approve_contract"
            )
        if state.status is not RunStatus.DRAFT and not state.approved_for(contract):
            raise ContractApprovalError(
                "non-draft state requires approval of the exact contract hash and version"
            )
        if current.status is RunStatus.DRAFT and state.status is not RunStatus.DRAFT:
            raise ContractApprovalError(
                "DRAFT can become ACTIVE only through approve_contract"
            )
        self._write_state(run_dir, state)

    def _write_state(self, run_dir: Path, state: RunState) -> None:
        """Write one already-validated state; lifecycle APIs own authorization."""

        _atomic_write(
            self.root,
            self._managed_path(run_dir / self.STATE_FILE),
            (state.canonical_json() + "\n").encode("utf-8"),
        )

    def approve_contract(
        self,
        run_id: str,
        *,
        contract_hash: str,
        contract_version: int,
    ) -> RunState:
        """Approve and activate exactly one persisted contract generation."""

        run_dir = self._require_run_dir(run_id)
        contract = self.load_contract(run_id)
        state = self.load_state(run_id)
        if contract_hash != contract.contract_hash:
            raise ContractApprovalError(
                "approval hash does not match the current contract"
            )
        if contract_version != contract.version:
            raise ContractApprovalError(
                "approval version does not match the current contract"
            )
        if state.status not in {RunStatus.DRAFT, RunStatus.ACTIVE}:
            raise ContractApprovalError(
                f"run status {state.status.value} cannot be approved"
            )
        if state.status is RunStatus.ACTIVE:
            if not state.approved_for(contract):
                raise ContractApprovalError(
                    "ACTIVE state does not contain the exact persisted approval"
                )
            return state

        approval = next(
            (
                event
                for event in reversed(self.read_events(run_id))
                if event.kind == "contract.approved"
                and event.payload.get("contract_hash") == contract.contract_hash
                and event.payload.get("contract_version") == contract.version
            ),
            None,
        )
        approved_at = (
            approval.occurred_at
            if approval is not None
            else _format_time(self._clock())
        )
        if approval is None:
            existing = self.read_events(run_id)
            approval = self.append_event(
                Event(
                    run_id=contract.run_id,
                    session_id=contract.session_id,
                    seq=existing[-1].seq + 1 if existing else 1,
                    kind="contract.approved",
                    occurred_at=approved_at,
                    payload={
                        "approved_at": approved_at,
                        "contract_hash": contract.contract_hash,
                        "contract_version": contract.version,
                    },
                )
            )
        approved = replace(
            state,
            status=RunStatus.ACTIVE,
            approved_hash=contract.contract_hash,
            approved_version=contract.version,
            approved_at=approval.occurred_at,
            updated_at=approval.occurred_at,
        )
        self._write_state(run_dir, approved)
        return approved

    def _read_events_unlocked(self, run_id: str, session_id: str) -> tuple[Event, ...]:
        events_path = self._managed_path(
            self._require_run_dir(run_id) / self.EVENTS_FILE
        )
        events: list[Event] = []
        expected_seq = 1
        for line_number, raw_line in enumerate(_read_bytes(events_path).splitlines(), start=1):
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

        lock_path = self._managed_path(run_dir / self.EVENTS_LOCK_FILE)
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
            events_path = self._managed_path(run_dir / self.EVENTS_FILE)
            content = _read_bytes(events_path)
            if content and not content.endswith(b"\n"):
                content += b"\n"
            content += (event.canonical_json() + "\n").encode("utf-8")
            _atomic_write(self.root, events_path, content)
        return event
