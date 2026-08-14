"""Run-scoped Codex hook entrypoints with exact repository/session binding.

The hooks are deliberately inert until ``activate_session`` records an explicit
binding for the current Codex session.  A new session can establish that binding
only through the literal ``$gauntlet-guto resume <run-id>`` command.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any, Mapping

from .binding import RunBinding
from .capsule import ContextCapsule, compact, hydrate
from .contracts import RunStatus, canonical_json, validate_identifier
from .request_ledger import CaptureReceiptStatus, RequestLedger, RequestRecord
from .store import RunStore, UnsafeManagedPathError, ensure_managed_path


_RESUME_PATTERN = re.compile(
    r"^\s*\$gauntlet-guto\s+resume\s+([A-Za-z0-9][A-Za-z0-9._-]{0,127})(?:\s|$)"
)
_RESUMABLE_STATUSES = frozenset(
    {RunStatus.ACTIVE, RunStatus.PARTIAL, RunStatus.STOPPED}
)
_IGNORE_PROBE = ".gauntlet/.gauntlet-guto-ignore-probe"


class HookBindingError(ValueError):
    """Raised when explicit activation cannot bind the requested run safely."""


def _run_git(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """Run one bounded, read-only Git probe without invoking a shell."""

    environment = os.environ.copy()
    for variable in (
        "GIT_COMMON_DIR",
        "GIT_DIR",
        "GIT_INDEX_FILE",
        "GIT_WORK_TREE",
    ):
        environment.pop(variable, None)
    try:
        return subprocess.run(
            ("git", "-C", os.fspath(root), *arguments),
            check=False,
            capture_output=True,
            env=environment,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise HookBindingError(
            "cannot prove that .gauntlet/ is excluded from Git"
        ) from exc


def require_ignored_local_state(repository_root: str | Path) -> None:
    """Fail before persistence unless a Git checkout ignores local state.

    A directory outside every Git worktree cannot be tracked and is therefore
    safe for direct-library and temporary-repository use. Inside a worktree we
    require both an untracked namespace and a positive ``git check-ignore`` for
    a representative child. This reads repository policy but never edits it.
    """

    root = _repository_path(repository_root)
    worktree = _run_git(root, "rev-parse", "--is-inside-work-tree")
    if worktree.returncode != 0:
        # ``git -C`` searches ancestors, so this means the path is outside any
        # Git worktree unless a visible repository marker is corrupt or Git
        # refused it. Fail closed for that ambiguous case.
        candidates = (root, *root.parents)
        if any((candidate / ".git").exists() for candidate in candidates):
            raise HookBindingError(
                "cannot inspect the Git worktree that contains .gauntlet/"
            )
        return
    if worktree.stdout.strip() != "true":
        raise HookBindingError("repository path is not inside a Git worktree")

    tracked = _run_git(root, "ls-files", "--", ".gauntlet")
    if tracked.returncode != 0:
        raise HookBindingError("cannot inspect tracked .gauntlet/ paths")
    if tracked.stdout.strip():
        raise HookBindingError(
            ".gauntlet/ already contains Git-tracked paths; local prompt "
            "capture is disabled"
        )

    ignored = _run_git(root, "check-ignore", "-q", "--", _IGNORE_PROBE)
    if ignored.returncode == 0:
        return
    if ignored.returncode == 1:
        raise HookBindingError(
            ".gauntlet/ is not Git-ignored; add '.gauntlet/' to .gitignore "
            "or .git/info/exclude before capturing prompts"
        )
    raise HookBindingError("cannot verify the Git ignore policy for .gauntlet/")


def _safe_repository_path(root: Path, path: Path) -> Path:
    try:
        return ensure_managed_path(root, path)
    except UnsafeManagedPathError as exc:
        raise HookBindingError(str(exc)) from exc


def _repository_path(value: str | Path) -> Path:
    root = Path(os.path.abspath(os.fspath(value)))
    return _safe_repository_path(root, root)


def _read_text(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "r", encoding="utf-8") as handle:
        return handle.read()


def _atomic_json(root: Path, path: Path, value: Mapping[str, Any]) -> None:
    path = _safe_repository_path(root, path)
    parent = _safe_repository_path(root, path.parent)
    parent.mkdir(parents=True, exist_ok=True)
    parent = _safe_repository_path(root, parent)
    path = _safe_repository_path(root, path)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=parent
    )
    temporary = _safe_repository_path(root, Path(temporary_name))
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(canonical_json(value) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        _safe_repository_path(root, temporary)
        _safe_repository_path(root, path)
        os.replace(temporary, path)
    finally:
        _safe_repository_path(root, temporary)
        temporary.unlink(missing_ok=True)


def _session_key(session_id: str) -> str:
    validate_identifier(session_id, field_name="active_session_id")
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def _repository_root(event: Mapping[str, Any]) -> Path | None:
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not cwd.strip():
        return None
    try:
        root = _repository_path(cwd)
    except HookBindingError:
        return None
    return root if root.is_dir() else None


def _session_id(event: Mapping[str, Any]) -> str | None:
    value = event.get("session_id")
    if not isinstance(value, str):
        return None
    try:
        return validate_identifier(value, field_name="session_id")
    except ValueError:
        return None


@dataclass(frozen=True, slots=True)
class SessionActivation:
    repository_root: str
    active_session_id: str
    run_binding: RunBinding
    capture_status: str = ""
    contract_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "repository_root": self.repository_root,
            "active_session_id": self.active_session_id,
            "run_binding": self.run_binding.to_dict(),
            "capture_status": self.capture_status,
            "contract_hash": self.contract_hash,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> SessionActivation:
        return cls(
            repository_root=str(value["repository_root"]),
            active_session_id=str(value["active_session_id"]),
            run_binding=RunBinding(**value["run_binding"]),
            capture_status=str(value.get("capture_status", "")),
            contract_hash=str(value.get("contract_hash", "")),
        )


class SessionBindingRegistry:
    """Explicit bindings local to one repository; never a global ACTIVE pointer."""

    def __init__(self, repository_root: str | Path) -> None:
        self.repository_root = _repository_path(repository_root)
        self.root = _safe_repository_path(
            self.repository_root,
            self.repository_root / ".gauntlet" / "bindings",
        )

    def _path(self, session_id: str) -> Path:
        return _safe_repository_path(
            self.repository_root,
            self.root / f"{_session_key(session_id)}.json",
        )

    def save(self, activation: SessionActivation) -> None:
        if _repository_path(activation.repository_root) != self.repository_root:
            raise HookBindingError("activation repository root does not match registry")
        _atomic_json(
            self.repository_root,
            self._path(activation.active_session_id),
            activation.to_dict(),
        )

    def load(self, session_id: str) -> SessionActivation | None:
        path = self._path(session_id)
        if not path.is_file():
            return None
        try:
            activation = SessionActivation.from_dict(json.loads(_read_text(path)))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None
        if activation.active_session_id != session_id:
            return None
        try:
            activation_root = _repository_path(activation.repository_root)
        except HookBindingError:
            return None
        if activation_root != self.repository_root:
            return None
        return activation


def _repository_identity(root: Path) -> str:
    metadata = _safe_repository_path(
        root, root / ".gauntlet" / "repository.json"
    )
    if metadata.is_file():
        try:
            value = json.loads(_read_text(metadata)).get("repository_identity")
            if isinstance(value, str) and value.strip():
                return value
        except (OSError, AttributeError, json.JSONDecodeError):
            pass
    return root.as_posix()


def repository_identity_for_root(repository_root: str | Path) -> str:
    return _repository_identity(_repository_path(repository_root))


def _definition_binding(root: Path, session_id: str) -> RunBinding:
    return RunBinding(_repository_identity(root), "definition", session_id)


def _definition_ledger(root: Path) -> RequestLedger:
    return RequestLedger(root / ".gauntlet" / "definition-requests")


def _failure_code(exc: BaseException) -> str:
    """Keep receipts diagnostic without persisting exception text or prompt data."""

    return type(exc).__name__


def _mark_failed(ledger: RequestLedger, binding: RunBinding, exc: BaseException) -> None:
    try:
        ledger.mark_receipt(
            binding,
            CaptureReceiptStatus.FAILED,
            error_code=_failure_code(exc),
        )
    except Exception:
        # The prompt hook remains fail-open. A ledger without a valid receipt is
        # still rejected by the explicitly hooked CLI path.
        return


def _capture_with_receipt(
    ledger: RequestLedger, binding: RunBinding, prompt: str
) -> bool:
    """Capture one prompt and receipt it; never block delivery of the prompt."""

    try:
        ledger.capture(binding, prompt)
        ledger.mark_receipt(binding, CaptureReceiptStatus.CAPTURED)
    except Exception as exc:
        _mark_failed(ledger, binding, exc)
        return False
    return True


def _verified_definition_capture(
    root: Path,
    session_id: str,
    *,
    allow_closed: bool,
) -> tuple[RequestLedger, RunBinding, tuple[RequestRecord, ...]] | None:
    """Return a receipt-bound definition inbox, or direct-CLI absence."""

    ledger = _definition_ledger(root)
    binding = _definition_binding(root, session_id)
    try:
        records = ledger.records(binding)
        receipt = ledger.receipt(binding)
    except (OSError, ValueError) as exc:
        raise HookBindingError(f"definition capture is unreadable: {exc}") from exc
    if not records and receipt is None:
        return None
    statuses = {CaptureReceiptStatus.CAPTURED}
    if allow_closed:
        statuses.add(CaptureReceiptStatus.CLOSED)
    try:
        ledger.verify_receipt(binding, allowed_statuses=frozenset(statuses))
    except (OSError, ValueError) as exc:
        raise HookBindingError(str(exc)) from exc
    if not records:
        raise HookBindingError("capture receipt exists without a captured request")
    return ledger, binding, records


def validate_definition_request(
    repository_root: str | Path, *, session_id: str, request_verbatim: str
) -> None:
    """Fail closed for a hooked definition; direct CLI starts remain supported."""

    root = _repository_path(repository_root)
    require_ignored_local_state(root)
    captured = _verified_definition_capture(root, session_id, allow_closed=False)
    if captured is None:
        return
    _, _, records = captured
    if records[0].text != request_verbatim:
        raise HookBindingError(
            "request_verbatim differs from the explicit invocation captured by the hook"
        )


def attach_definition_requests(
    repository_root: str | Path,
    *,
    binding: RunBinding,
    request_verbatim: str,
) -> tuple[int, int]:
    """Copy a verified definition inbox, then durably close that capture window."""

    root = _repository_path(repository_root)
    captured = _verified_definition_capture(
        root, binding.session_id, allow_closed=True
    )
    source_ledger: RequestLedger | None
    definition_binding: RunBinding | None
    if captured is None:
        source_ledger = None
        definition_binding = None
        source = ()
    else:
        source_ledger, definition_binding, source = captured
    if source and source[0].text != request_verbatim:
        raise HookBindingError(
            "request_verbatim differs from the explicit invocation captured by the hook"
        )
    destination = RequestLedger(root / ".gauntlet" / "requests")
    existing = destination.records(binding)
    if not source:
        if existing and existing[0].text != request_verbatim:
            raise HookBindingError(
                "durable request anchor differs from the approved contract request"
            )
        if not existing:
            destination.capture(binding, request_verbatim)
            destination.mark_receipt(binding, CaptureReceiptStatus.CLOSED)
            return 0, 1
        destination.mark_receipt(binding, CaptureReceiptStatus.CLOSED)
        return 0, 0
    expected = source
    if existing and tuple(record.text for record in existing) != tuple(
        record.text for record in expected[: len(existing)]
    ):
        raise HookBindingError("durable request inbox diverges from definition capture")
    copied = 0
    for record in source[len(existing) :]:
        destination.capture(binding, record.text)
        copied += 1
    assert source_ledger is not None and definition_binding is not None
    source_ledger.mark_receipt(definition_binding, CaptureReceiptStatus.CLOSED)
    destination.mark_receipt(binding, CaptureReceiptStatus.CLOSED)
    return len(source), copied


def _build_capsule(root: Path, activation: SessionActivation) -> ContextCapsule:
    store = RunStore(root / ".gauntlet" / "runs")
    binding = activation.run_binding
    contract = store.load_contract(binding.run_id)
    state = store.load_state(binding.run_id)
    if (contract.session_id, state.session_id) != (
        binding.session_id,
        binding.session_id,
    ):
        raise HookBindingError("persisted run session does not match the binding")
    if not state.approved_for(contract):
        raise HookBindingError(
            "persisted run lacks approval for the exact contract hash and version"
        )

    request_ledger = RequestLedger(root / ".gauntlet" / "requests")
    adopted_decisions = tuple(
        decision.compact_line()
        for decision in request_ledger.decisions(binding)
    )

    existing = hydrate(store.run_dir(binding.run_id) / "capsule.json", binding)
    if existing is not None and existing.contract_hash == contract.contract_hash:
        return ContextCapsule.build(
            binding,
            contract,
            state,
            decisions=tuple(dict.fromkeys((*existing.decisions, *adopted_decisions))),
            evidence_refs=existing.evidence_refs,
            gaps=existing.gaps,
            next_action=existing.next_action,
            artifact_refs=existing.artifact_refs,
        )

    gaps = () if state.status is RunStatus.SATISFIED else tuple(
        criterion.id for criterion in contract.criteria
    )
    next_action = (
        "Inspect final evidence; the run is already satisfied."
        if not gaps
        else f"Continue the smallest action for unproven criterion {gaps[0]}."
    )
    return ContextCapsule.build(
        binding,
        contract,
        state,
        decisions=(f"approved contract {contract.contract_hash}", *adopted_decisions),
        evidence_refs=(f".gauntlet/runs/{binding.run_id}/events.jsonl",),
        gaps=gaps,
        next_action=next_action,
        artifact_refs=(
            f".gauntlet/runs/{binding.run_id}/contract.json",
            f".gauntlet/runs/{binding.run_id}/state.json",
        ),
    )


def _persist_capsule(root: Path, activation: SessionActivation) -> ContextCapsule:
    store = RunStore(root / ".gauntlet" / "runs")
    state = store.load_state(activation.run_binding.run_id)
    store.save_state(state)
    capsule = _build_capsule(root, activation)
    compact(capsule, store.run_dir(activation.run_binding.run_id) / "capsule.json")
    return capsule


def _context_output(capsule: ContextCapsule, *, event_name: str) -> dict[str, Any]:
    return {
        "hookSpecificOutput": {
            "hookEventName": event_name,
            "additionalContext": capsule.render(),
        }
    }


def _bootstrap_output(
    root: Path, session_id: str, *, capture_succeeded: bool = True
) -> dict[str, Any]:
    capture_note = (
        "The explicit invocation and later definition amendments are being "
        "captured verbatim until CLI start closes this window.\n"
        if capture_succeeded
        else "No capture window is open; CLI start will reject this hooked "
        "definition. Confirm that .gauntlet/ is Git-ignored and untracked, "
        "then use a fresh session after a closed window or repair capture "
        "storage after a failure.\n"
    )
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                "Explicit $gauntlet-guto activation detected. No run is bound yet.\n"
                f"Codex session id: {session_id}\n"
                f"Repository root: {root.as_posix()}\n"
                f"{capture_note}"
                "Use this exact session id when creating the draft and bind it after "
                "the exact contract hash is approved. Ordinary prompts must not activate "
                "the runtime.\n"
            ),
        }
    }


def activate_session(
    repository_root: str | Path,
    *,
    run_id: str,
    active_session_id: str,
    repository_identity: str | None = None,
) -> SessionActivation:
    """Explicitly bind a Codex session to one existing non-draft run."""

    root = _repository_path(repository_root)
    validate_identifier(run_id, field_name="run_id")
    validate_identifier(active_session_id, field_name="active_session_id")
    store = RunStore(root / ".gauntlet" / "runs")
    contract = store.load_contract(run_id)
    state = store.load_state(run_id)
    if state.status not in _RESUMABLE_STATUSES:
        raise HookBindingError(
            f"run {run_id} is {state.status.value}; approve its current hash before resume"
        )
    if not state.approved_for(contract):
        raise HookBindingError(
            f"run {run_id} lacks approval for the exact contract hash and version"
        )
    identity = repository_identity or _repository_identity(root)
    if not identity.strip():
        raise HookBindingError("repository_identity must not be empty")
    durable = RunBinding(identity, run_id, contract.session_id)
    activation = SessionActivation(
        root.as_posix(),
        active_session_id,
        durable,
        capture_status=state.status.value,
        contract_hash=contract.contract_hash,
    )
    attach_definition_requests(
        root,
        binding=durable,
        request_verbatim=contract.request_verbatim,
    )
    RequestLedger(root / ".gauntlet" / "requests").mark_receipt(
        durable, CaptureReceiptStatus.CAPTURED
    )
    registry = SessionBindingRegistry(root)
    registry.save(activation)
    _atomic_json(
        root,
        root / ".gauntlet" / "repository.json",
        {"repository_identity": identity},
    )
    _persist_capsule(root, activation)
    return activation


def _matching_activation(event: Mapping[str, Any]) -> tuple[Path, SessionActivation] | None:
    root = _repository_root(event)
    session_id = _session_id(event)
    if root is None or session_id is None:
        return None
    activation = SessionBindingRegistry(root).load(session_id)
    if activation is None:
        return None
    try:
        store = RunStore(root / ".gauntlet" / "runs")
        contract = store.load_contract(activation.run_binding.run_id)
        state = store.load_state(activation.run_binding.run_id)
    except (OSError, ValueError):
        return None
    if state.status not in _RESUMABLE_STATUSES:
        return None
    if not state.approved_for(contract):
        return None
    if activation.capture_status != state.status.value:
        return None
    if activation.contract_hash != contract.contract_hash:
        return None
    if contract.session_id != activation.run_binding.session_id:
        return None
    try:
        RequestLedger(root / ".gauntlet" / "requests").verify_receipt(
            activation.run_binding,
            allowed_statuses=frozenset({CaptureReceiptStatus.CAPTURED}),
        )
    except (OSError, ValueError):
        return None
    return root, activation


def _close_stale_capture_window(root: Path, session_id: str) -> None:
    """Close a binding whose persisted run status/hash moved since activation."""

    activation = SessionBindingRegistry(root).load(session_id)
    if activation is None:
        return
    try:
        store = RunStore(root / ".gauntlet" / "runs")
        contract = store.load_contract(activation.run_binding.run_id)
        state = store.load_state(activation.run_binding.run_id)
        stale = (
            activation.capture_status != state.status.value
            or activation.contract_hash != contract.contract_hash
            or contract.session_id != activation.run_binding.session_id
            or not state.approved_for(contract)
        )
        if not stale:
            return
        ledger = RequestLedger(root / ".gauntlet" / "requests")
        receipt = ledger.receipt(activation.run_binding)
        if receipt is not None and receipt.status is CaptureReceiptStatus.CAPTURED:
            ledger.mark_receipt(
                activation.run_binding, CaptureReceiptStatus.CLOSED
            )
    except (OSError, ValueError):
        return


def _capture_definition_prompt(
    root: Path,
    session_id: str,
    prompt: str,
    *,
    explicit_invocation: bool,
) -> bool:
    ledger = _definition_ledger(root)
    binding = _definition_binding(root, session_id)
    try:
        receipt = ledger.receipt(binding)
        records = ledger.records(binding)
    except Exception as exc:
        _mark_failed(ledger, binding, exc)
        return False

    if receipt is None:
        if records:
            _mark_failed(
                ledger,
                binding,
                ValueError("definition inbox exists without a capture receipt"),
            )
            return False
        if not explicit_invocation:
            return False
        try:
            require_ignored_local_state(root)
        except HookBindingError:
            # There is deliberately no failure receipt here: creating one
            # would itself violate the consumer repository's ignore policy.
            return False
        try:
            _atomic_json(
                root,
                root / ".gauntlet" / "repository.json",
                {"repository_identity": binding.repository_identity},
            )
        except Exception as exc:
            _mark_failed(ledger, binding, exc)
            return False
        return _capture_with_receipt(ledger, binding, prompt)

    if receipt.status is not CaptureReceiptStatus.CAPTURED:
        return False
    try:
        ledger.verify_receipt(
            binding,
            allowed_statuses=frozenset({CaptureReceiptStatus.CAPTURED}),
        )
    except Exception as exc:
        _mark_failed(ledger, binding, exc)
        return False
    return _capture_with_receipt(ledger, binding, prompt)


def handle_user_prompt(event: Mapping[str, Any]) -> dict[str, Any] | None:
    """Capture only a bound prompt; explicit skill resume can create the binding."""

    if event.get("hook_event_name") != "UserPromptSubmit":
        return None
    root = _repository_root(event)
    session_id = _session_id(event)
    prompt = event.get("prompt")
    if root is None or session_id is None or not isinstance(prompt, str) or not prompt:
        return None

    matched = _matching_activation(event)
    explicitly_resumed = False
    if matched is None:
        resume = _RESUME_PATTERN.match(prompt)
        if resume is None:
            _close_stale_capture_window(root, session_id)
            explicit_invocation = bool(
                re.match(r"^\s*\$gauntlet-guto(?:\s|$)", prompt)
            )
            captured = _capture_definition_prompt(
                root,
                session_id,
                prompt,
                explicit_invocation=explicit_invocation,
            )
            if explicit_invocation:
                return _bootstrap_output(
                    root, session_id, capture_succeeded=captured
                )
            return None
        try:
            activation = activate_session(
                root,
                run_id=resume.group(1),
                active_session_id=session_id,
            )
        except (OSError, ValueError):
            return None
        matched = (root, activation)
        explicitly_resumed = True

    matched_root, activation = matched
    _capture_with_receipt(
        RequestLedger(matched_root / ".gauntlet" / "requests"),
        activation.run_binding,
        prompt,
    )
    if explicitly_resumed:
        return _context_output(
            _build_capsule(matched_root, activation),
            event_name="UserPromptSubmit",
        )
    return None


def record_user_prompt_failure(
    event: Mapping[str, Any], exc: BaseException
) -> None:
    """Best-effort durable failure receipt for the hook entrypoint's last resort."""

    root = _repository_root(event)
    session_id = _session_id(event)
    prompt = event.get("prompt")
    if root is None or session_id is None or not isinstance(prompt, str) or not prompt:
        return
    activation = SessionBindingRegistry(root).load(session_id)
    if activation is not None:
        try:
            require_ignored_local_state(root)
        except HookBindingError:
            return
        _mark_failed(
            RequestLedger(root / ".gauntlet" / "requests"),
            activation.run_binding,
            exc,
        )
        return
    ledger = _definition_ledger(root)
    binding = _definition_binding(root, session_id)
    try:
        existing_flow = ledger.receipt(binding) is not None or bool(
            ledger.records(binding)
        )
    except Exception:
        existing_flow = True
    if existing_flow or re.match(r"^\s*\$gauntlet-guto(?:\s|$)", prompt):
        try:
            require_ignored_local_state(root)
        except HookBindingError:
            return
        _mark_failed(ledger, binding, exc)


def handle_precompact(event: Mapping[str, Any]) -> bool:
    """Persist a capsule for exactly the active binding; otherwise do nothing."""

    if event.get("hook_event_name") != "PreCompact":
        return False
    matched = _matching_activation(event)
    if matched is None:
        return False
    root, activation = matched
    _persist_capsule(root, activation)
    return True


def handle_session_start(event: Mapping[str, Any]) -> dict[str, Any] | None:
    """Reinject only an exact current-session binding; never select a recent run."""

    if event.get("hook_event_name") != "SessionStart":
        return None
    matched = _matching_activation(event)
    if matched is None:
        return None
    root, activation = matched
    store = RunStore(root / ".gauntlet" / "runs")
    capsule = hydrate(
        store.run_dir(activation.run_binding.run_id) / "capsule.json",
        activation.run_binding,
    )
    if capsule is None:
        capsule = _persist_capsule(root, activation)
    return _context_output(capsule, event_name="SessionStart")


# ``hooks._entrypoint`` uses this only if an unexpected exception escapes the
# handler. Normal prompts still return success; explicit capture state becomes
# durably FAILED when the repository remains writable.
setattr(handle_user_prompt, "__hook_failure_handler__", record_user_prompt_failure)


__all__ = [
    "HookBindingError",
    "SessionActivation",
    "SessionBindingRegistry",
    "activate_session",
    "attach_definition_requests",
    "handle_precompact",
    "handle_session_start",
    "handle_user_prompt",
    "record_user_prompt_failure",
    "require_ignored_local_state",
    "repository_identity_for_root",
    "validate_definition_request",
]
