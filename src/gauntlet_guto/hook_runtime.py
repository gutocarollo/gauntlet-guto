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
import tempfile
from typing import Any, Mapping

from .binding import RunBinding
from .capsule import ContextCapsule, compact, hydrate
from .contracts import RunStatus, canonical_json, validate_identifier
from .request_ledger import RequestLedger
from .store import RunStore


_RESUME_PATTERN = re.compile(
    r"^\s*\$gauntlet-guto\s+resume\s+([A-Za-z0-9][A-Za-z0-9._-]{0,127})(?:\s|$)"
)
_ACTIVE_STATUSES = frozenset(
    {RunStatus.ACTIVE, RunStatus.PARTIAL, RunStatus.STOPPED}
)


class HookBindingError(ValueError):
    """Raised when explicit activation cannot bind the requested run safely."""


def _atomic_json(path: Path, value: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(canonical_json(value) + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _session_key(session_id: str) -> str:
    validate_identifier(session_id, field_name="active_session_id")
    return hashlib.sha256(session_id.encode("utf-8")).hexdigest()


def _repository_root(event: Mapping[str, Any]) -> Path | None:
    cwd = event.get("cwd")
    if not isinstance(cwd, str) or not cwd.strip():
        return None
    root = Path(cwd).resolve()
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

    def to_dict(self) -> dict[str, Any]:
        return {
            "repository_root": self.repository_root,
            "active_session_id": self.active_session_id,
            "run_binding": self.run_binding.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> SessionActivation:
        return cls(
            repository_root=str(value["repository_root"]),
            active_session_id=str(value["active_session_id"]),
            run_binding=RunBinding(**value["run_binding"]),
        )


class SessionBindingRegistry:
    """Explicit bindings local to one repository; never a global ACTIVE pointer."""

    def __init__(self, repository_root: str | Path) -> None:
        self.repository_root = Path(repository_root).resolve()
        self.root = self.repository_root / ".gauntlet" / "bindings"

    def _path(self, session_id: str) -> Path:
        return self.root / f"{_session_key(session_id)}.json"

    def save(self, activation: SessionActivation) -> None:
        if Path(activation.repository_root).resolve() != self.repository_root:
            raise HookBindingError("activation repository root does not match registry")
        _atomic_json(self._path(activation.active_session_id), activation.to_dict())

    def load(self, session_id: str) -> SessionActivation | None:
        path = self._path(session_id)
        if not path.is_file():
            return None
        try:
            activation = SessionActivation.from_dict(json.loads(path.read_text()))
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None
        if activation.active_session_id != session_id:
            return None
        if Path(activation.repository_root).resolve() != self.repository_root:
            return None
        return activation


def _repository_identity(root: Path) -> str:
    metadata = root / ".gauntlet" / "repository.json"
    if metadata.is_file():
        try:
            value = json.loads(metadata.read_text()).get("repository_identity")
            if isinstance(value, str) and value.strip():
                return value
        except (OSError, AttributeError, json.JSONDecodeError):
            pass
    return root.as_posix()


def repository_identity_for_root(repository_root: str | Path) -> str:
    return _repository_identity(Path(repository_root).resolve())


def _definition_binding(root: Path, session_id: str) -> RunBinding:
    return RunBinding(_repository_identity(root), "definition", session_id)


def _definition_ledger(root: Path) -> RequestLedger:
    return RequestLedger(root / ".gauntlet" / "definition-requests")


def _definition_records(root: Path, session_id: str):
    return _definition_ledger(root).records(_definition_binding(root, session_id))


def validate_definition_request(
    repository_root: str | Path, *, session_id: str, request_verbatim: str
) -> None:
    """Reject a draft whose claimed anchor differs from the captured first prompt."""

    root = Path(repository_root).resolve()
    records = _definition_records(root, session_id)
    if records and records[0].text != request_verbatim:
        raise HookBindingError(
            "request_verbatim differs from the explicit invocation captured by the hook"
        )


def attach_definition_requests(
    repository_root: str | Path,
    *,
    binding: RunBinding,
    request_verbatim: str,
) -> tuple[int, int]:
    """Copy only unseen definition prompts into one durable run inbox."""

    root = Path(repository_root).resolve()
    source = _definition_records(root, binding.session_id)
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
            return 0, 1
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

    existing = hydrate(store.run_dir(binding.run_id) / "capsule.json", binding)
    if existing is not None and existing.contract_hash == contract.contract_hash:
        return ContextCapsule.build(
            binding,
            contract,
            state,
            decisions=existing.decisions,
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
        decisions=(f"approved contract {contract.contract_hash}",),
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


def _bootstrap_output(root: Path, session_id: str) -> dict[str, Any]:
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": (
                "Explicit $gauntlet-guto activation detected. No run is bound yet.\n"
                f"Codex session id: {session_id}\n"
                f"Repository root: {root.as_posix()}\n"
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

    root = Path(repository_root).resolve()
    validate_identifier(run_id, field_name="run_id")
    validate_identifier(active_session_id, field_name="active_session_id")
    store = RunStore(root / ".gauntlet" / "runs")
    contract = store.load_contract(run_id)
    state = store.load_state(run_id)
    if state.status not in _ACTIVE_STATUSES:
        raise HookBindingError(
            f"run {run_id} is {state.status.value}; approve its current hash before resume"
        )
    identity = repository_identity or _repository_identity(root)
    if not identity.strip():
        raise HookBindingError("repository_identity must not be empty")
    durable = RunBinding(identity, run_id, contract.session_id)
    activation = SessionActivation(root.as_posix(), active_session_id, durable)
    attach_definition_requests(
        root,
        binding=durable,
        request_verbatim=contract.request_verbatim,
    )
    registry = SessionBindingRegistry(root)
    registry.save(activation)
    _atomic_json(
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
    if state.status not in _ACTIVE_STATUSES:
        return None
    if contract.session_id != activation.run_binding.session_id:
        return None
    return root, activation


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
            definition_binding = _definition_binding(root, session_id)
            definition_ledger = _definition_ledger(root)
            existing_definition = definition_ledger.records(definition_binding)
            if existing_definition:
                definition_ledger.capture(definition_binding, prompt)
                return None
            if re.match(r"^\s*\$gauntlet-guto(?:\s|$)", prompt):
                _atomic_json(
                    root / ".gauntlet" / "repository.json",
                    {"repository_identity": definition_binding.repository_identity},
                )
                definition_ledger.capture(definition_binding, prompt)
                return _bootstrap_output(root, session_id)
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
    RequestLedger(matched_root / ".gauntlet" / "requests").capture(
        activation.run_binding, prompt
    )
    if explicitly_resumed:
        return _context_output(
            _build_capsule(matched_root, activation),
            event_name="UserPromptSubmit",
        )
    return None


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


__all__ = [
    "HookBindingError",
    "SessionActivation",
    "SessionBindingRegistry",
    "activate_session",
    "attach_definition_requests",
    "handle_precompact",
    "handle_session_start",
    "handle_user_prompt",
    "repository_identity_for_root",
    "validate_definition_request",
]
