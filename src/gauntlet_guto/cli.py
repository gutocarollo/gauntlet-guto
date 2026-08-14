"""Small, explicit CLI for defining and approving Gauntlet runs.

This module deliberately performs no model calls, networking, or agent dispatch.
Only ``status`` and ``list`` are read-only; lifecycle commands mutate local,
run-scoped state and never dispatch a model or agent.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from .contracts import (
    Boundaries,
    ContractError,
    Criterion,
    ProofContract,
    RunContract,
    RunStatus,
    canonical_json,
)
from .events import Event, EventLogError
from .binding import RunBinding
from .hook_runtime import (
    activate_session,
    attach_definition_requests,
    repository_identity_for_root,
    validate_definition_request,
)
from .store import RunStore, StoreError
from .pause import PauseStore


DEFAULT_STORE = Path(".gauntlet") / "runs"


class CLIError(ValueError):
    """An actionable user input or local-state error."""

    def __init__(self, message: str, *, next_action: str) -> None:
        super().__init__(message)
        self.next_action = next_action


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _read_text(path: Path, *, field_name: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise CLIError(
            f"{field_name}: cannot read {path}: {exc}",
            next_action=f"provide a readable UTF-8 file for {field_name}",
        ) from exc


def _as_mapping(value: object, *, field_name: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping) or not all(
        isinstance(key, str) for key in value
    ):
        raise CLIError(
            f"{field_name} must be a JSON object",
            next_action=f"replace {field_name} with a JSON object",
        )
    return value


def _required(mapping: Mapping[str, Any], key: str, *, parent: str) -> Any:
    if key not in mapping:
        field_name = f"{parent}.{key}" if parent else key
        raise CLIError(
            f"missing required field {field_name}",
            next_action=f"add {field_name} to the definition file",
        )
    return mapping[key]


def _non_empty_string(value: object, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CLIError(
            f"{field_name} must be a non-empty string",
            next_action=f"set {field_name} to a concrete non-empty string",
        )
    return value


def _string_list(value: object, *, field_name: str) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise CLIError(
            f"{field_name} must be a JSON array of strings",
            next_action=f"set {field_name} to a JSON array, even when empty",
        )
    return tuple(
        _non_empty_string(item, field_name=f"{field_name}[{index}]")
        for index, item in enumerate(value)
    )


def _reject_unknown(
    mapping: Mapping[str, Any], allowed: set[str], *, field_name: str
) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        rendered = ", ".join(
            f"{field_name}.{key}" if field_name else key for key in unknown
        )
        raise CLIError(
            f"unsupported field(s): {rendered}",
            next_action="remove unsupported fields or move them to an explicit artifact",
        )


def _load_definition(path: Path) -> tuple[str, tuple[Criterion, ...], Boundaries]:
    raw = _read_text(path, field_name="definition")
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise CLIError(
            f"definition JSON is invalid at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            next_action="fix the JSON syntax and run the command again",
        ) from exc

    definition = _as_mapping(parsed, field_name="definition")
    _reject_unknown(
        definition, {"objective", "criteria", "boundaries"}, field_name="definition"
    )
    objective = _non_empty_string(
        _required(definition, "objective", parent=""), field_name="objective"
    )

    criteria_value = _required(definition, "criteria", parent="")
    if not isinstance(criteria_value, list) or not criteria_value:
        raise CLIError(
            "criteria must be a non-empty JSON array",
            next_action="add at least one criterion with a proof_contract",
        )
    criteria: list[Criterion] = []
    for index, item in enumerate(criteria_value):
        criterion_path = f"criteria[{index}]"
        criterion = _as_mapping(item, field_name=criterion_path)
        _reject_unknown(
            criterion,
            {"id", "statement", "proof_contract"},
            field_name=criterion_path,
        )
        proof_path = f"{criterion_path}.proof_contract"
        proof = _as_mapping(
            _required(criterion, "proof_contract", parent=criterion_path),
            field_name=proof_path,
        )
        _reject_unknown(
            proof,
            {"proof_type", "procedure", "success_condition"},
            field_name=proof_path,
        )
        criteria.append(
            Criterion(
                id=_non_empty_string(
                    _required(criterion, "id", parent=criterion_path),
                    field_name=f"{criterion_path}.id",
                ),
                statement=_non_empty_string(
                    _required(criterion, "statement", parent=criterion_path),
                    field_name=f"{criterion_path}.statement",
                ),
                proof_contract=ProofContract(
                    proof_type=_non_empty_string(
                        _required(proof, "proof_type", parent=proof_path),
                        field_name=f"{proof_path}.proof_type",
                    ),
                    procedure=_non_empty_string(
                        _required(proof, "procedure", parent=proof_path),
                        field_name=f"{proof_path}.procedure",
                    ),
                    success_condition=_non_empty_string(
                        _required(proof, "success_condition", parent=proof_path),
                        field_name=f"{proof_path}.success_condition",
                    ),
                ),
            )
        )

    boundaries_path = "boundaries"
    boundaries_value = _as_mapping(
        _required(definition, "boundaries", parent=""), field_name=boundaries_path
    )
    _reject_unknown(
        boundaries_value,
        {"in_scope", "out_of_scope", "constraints"},
        field_name=boundaries_path,
    )
    boundaries = Boundaries(
        in_scope=_string_list(
            _required(boundaries_value, "in_scope", parent=boundaries_path),
            field_name="boundaries.in_scope",
        ),
        out_of_scope=_string_list(
            _required(boundaries_value, "out_of_scope", parent=boundaries_path),
            field_name="boundaries.out_of_scope",
        ),
        constraints=_string_list(
            _required(boundaries_value, "constraints", parent=boundaries_path),
            field_name="boundaries.constraints",
        ),
    )
    return objective, tuple(criteria), boundaries


def _next_sequence(store: RunStore, run_id: str) -> int:
    events = store.read_events(run_id)
    return events[-1].seq + 1 if events else 1


def _append_event(
    store: RunStore,
    *,
    contract: RunContract,
    kind: str,
    occurred_at: str,
    payload: Mapping[str, Any],
) -> Event:
    return store.append_event(
        Event(
            run_id=contract.run_id,
            session_id=contract.session_id,
            seq=_next_sequence(store, contract.run_id),
            kind=kind,
            occurred_at=occurred_at,
            payload=payload,
        )
    )


def _status_payload(store: RunStore, run_id: str) -> dict[str, Any]:
    contract = store.load_contract(run_id)
    state = store.load_state(run_id)
    if (
        state.contract_hash != contract.contract_hash
        or state.contract_version != contract.version
    ):
        raise CLIError(
            f"state.contract_hash/version does not match contract.json for run {run_id}",
            next_action="repair or restore the interrupted definition update before continuing",
        )
    if state.status is not RunStatus.DRAFT and not state.approved_for(contract):
        raise CLIError(
            f"run {run_id} has no approval for the current contract hash and version",
            next_action="return the run to DRAFT and approve the exact current contract",
        )
    pause_store = PauseStore(store.run_dir(run_id))
    pause = pause_store.load(run_id)
    return {
        "run_id": contract.run_id,
        "session_id": contract.session_id,
        "status": state.status.value,
        "contract_hash": contract.contract_hash,
        "contract_version": contract.version,
        "budget_seconds": contract.budget_seconds,
        "approved_at": state.approved_at,
        "approved_hash": state.approved_hash,
        "approved_version": state.approved_version,
        "updated_at": state.updated_at,
        "pause": pause.to_dict() if pause is not None else None,
    }


def _command_pause(args: argparse.Namespace, store: RunStore) -> int:
    store.load_state(args.run_id)
    record = PauseStore(store.run_dir(args.run_id)).pause(
        args.run_id, reason=args.reason, duration=args.duration
    )
    print(canonical_json(record.to_dict()))
    return 0


def _command_resume(args: argparse.Namespace, store: RunStore) -> int:
    store.load_state(args.run_id)
    record = PauseStore(store.run_dir(args.run_id)).resume(args.run_id)
    print(canonical_json({"run_id": args.run_id, "resumed": record is not None}))
    return 0


def _atomic_replace_contract(store: RunStore, contract: RunContract) -> None:
    """Replace contract.json durably; RunStore currently exposes no amend method."""

    contract_path = store.run_dir(contract.run_id) / RunStore.CONTRACT_FILE
    if not contract_path.is_file():
        raise CLIError(
            f"contract.json does not exist for run {contract.run_id}",
            next_action="start the run explicitly before defining an amendment",
        )
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=".contract.json.", suffix=".tmp", dir=contract_path.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write((contract.canonical_json() + "\n").encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, contract_path)
        directory = os.open(contract_path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def _material_payload(contract: RunContract) -> dict[str, Any]:
    return {
        "objective": contract.objective,
        "criteria": [criterion.to_dict() for criterion in contract.criteria],
        "boundaries": contract.boundaries.to_dict(),
    }


def _command_start(args: argparse.Namespace, store: RunStore) -> int:
    objective, criteria, boundaries = _load_definition(args.definition)
    request = (
        args.request
        if args.request is not None
        else _read_text(args.request_file, field_name="request_file")
    )
    contract = RunContract(
        run_id=args.run_id,
        session_id=args.session_id,
        request_verbatim=request,
        objective=objective,
        criteria=criteria,
        boundaries=boundaries,
    )
    repository_root = _repository_root_for_local_store(store)
    if repository_root is not None:
        validate_definition_request(
            repository_root,
            session_id=contract.session_id,
            request_verbatim=contract.request_verbatim,
        )
    state = store.create_draft(contract)
    _append_event(
        store,
        contract=contract,
        kind="contract.started",
        occurred_at=state.created_at,
        payload={
            "contract_hash": contract.contract_hash,
            "contract_version": contract.version,
        },
    )
    if repository_root is not None:
        attach_definition_requests(
            repository_root,
            binding=RunBinding(
                repository_identity=repository_identity_for_root(repository_root),
                run_id=contract.run_id,
                session_id=contract.session_id,
            ),
            request_verbatim=contract.request_verbatim,
        )
    print(canonical_json(_status_payload(store, contract.run_id)))
    return 0


def _command_define(args: argparse.Namespace, store: RunStore) -> int:
    current = store.load_contract(args.run_id)
    state = store.load_state(args.run_id)
    objective, criteria, boundaries = _load_definition(args.definition)
    amended = RunContract(
        run_id=current.run_id,
        session_id=current.session_id,
        request_verbatim=current.request_verbatim,
        objective=objective,
        criteria=criteria,
        boundaries=boundaries,
        budget_seconds=current.budget_seconds,
        version=current.version + 1,
    )
    if _material_payload(amended) == _material_payload(current):
        raise CLIError(
            "definition contains no material change",
            next_action="change objective, criteria, proof contracts, or boundaries before defining",
        )

    changed_at = _now()
    _atomic_replace_contract(store, amended)
    store.save_state(
        replace(
            state,
            status=RunStatus.DRAFT,
            contract_hash=amended.contract_hash,
            contract_version=amended.version,
            approved_hash=None,
            approved_version=None,
            approved_at=None,
            updated_at=changed_at,
        )
    )
    _append_event(
        store,
        contract=amended,
        kind="contract.defined",
        occurred_at=changed_at,
        payload={
            "previous_contract_hash": current.contract_hash,
            "contract_hash": amended.contract_hash,
            "contract_version": amended.version,
            "approval_invalidated": state.approved_hash is not None,
        },
    )
    print(canonical_json(_status_payload(store, amended.run_id)))
    return 0


def _command_approve(args: argparse.Namespace, store: RunStore) -> int:
    contract = store.load_contract(args.run_id)
    state = store.load_state(args.run_id)
    if args.contract_hash != contract.contract_hash:
        raise CLIError(
            "contract_hash does not match the current contract version",
            next_action=f"review contract version {contract.version} and approve hash {contract.contract_hash}",
        )
    if any(
        not criterion.proof_contract.proof_type.strip()
        or not criterion.proof_contract.procedure.strip()
        or not criterion.proof_contract.success_condition.strip()
        for criterion in contract.criteria
    ):
        raise CLIError(
            "criteria contains an incomplete proof_contract",
            next_action="define proof_type, procedure, and success_condition for every criterion",
        )
    if state.status not in {RunStatus.DRAFT, RunStatus.ACTIVE}:
        raise CLIError(
            f"run status {state.status.value} cannot be approved",
            next_action="create a material definition amendment to return the run to DRAFT",
        )

    store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    print(canonical_json(_status_payload(store, contract.run_id)))
    return 0


def _print_runs(store: RunStore, run_id: str | None = None) -> int:
    if run_id is not None:
        print(canonical_json(_status_payload(store, run_id)))
        return 0
    run_ids = store.list_run_ids()
    if not run_ids:
        print("no runs")
        return 0
    print(canonical_json([_status_payload(store, item) for item in run_ids]))
    return 0


def _repository_root_for_local_store(store: RunStore) -> Path | None:
    resolved = store.root.resolve()
    if resolved.name != "runs" or resolved.parent.name != ".gauntlet":
        return None
    return resolved.parent.parent


def _command_activate(args: argparse.Namespace, store: RunStore) -> int:
    repository_root = args.repository_root.resolve()
    expected_store = repository_root / ".gauntlet" / "runs"
    if store.root.resolve() != expected_store:
        raise CLIError(
            f"hook activation requires store {expected_store}",
            next_action="use the repository-local .gauntlet/runs store for hook recovery",
        )
    activation = activate_session(
        repository_root,
        run_id=args.run_id,
        active_session_id=args.session_id,
        repository_identity=args.repository_identity,
    )
    print(canonical_json({"activated": activation.to_dict()}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gauntlet-guto")
    parser.add_argument(
        "--store",
        type=Path,
        default=DEFAULT_STORE,
        help="per-run store root (default: .gauntlet/runs)",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    start = commands.add_parser("start", help="explicitly create one DRAFT run")
    start.add_argument("--run-id", required=True)
    start.add_argument("--session-id", required=True)
    request = start.add_mutually_exclusive_group(required=True)
    request.add_argument("--request")
    request.add_argument("--request-file", type=Path)
    start.add_argument("--definition", required=True, type=Path)

    define = commands.add_parser("define", help="apply one material definition amendment")
    define.add_argument("run_id")
    define.add_argument("--definition", required=True, type=Path)

    approve = commands.add_parser("approve", help="approve the exact current contract hash")
    approve.add_argument("run_id")
    approve.add_argument("--hash", dest="contract_hash", required=True)

    activate = commands.add_parser(
        "activate", help="bind one approved run to the exact current Codex session"
    )
    activate.add_argument("run_id")
    activate.add_argument("--session-id", required=True)
    activate.add_argument("--repository-root", type=Path, default=Path.cwd())
    activate.add_argument("--repository-identity")

    pause = commands.add_parser("pause", help="pause a run (default: 24 hours)")
    pause.add_argument("run_id")
    pause.add_argument("--duration", default="24h")
    pause.add_argument("--reason", required=True)

    resume = commands.add_parser("resume", help="explicitly clear a run pause")
    resume.add_argument("run_id")

    status = commands.add_parser("status", help="show one run or all runs without mutation")
    status.add_argument("run_id", nargs="?")

    commands.add_parser("list", help="list all runs without mutation")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    store = RunStore(args.store)
    try:
        if args.command == "start":
            return _command_start(args, store)
        if args.command == "define":
            return _command_define(args, store)
        if args.command == "approve":
            return _command_approve(args, store)
        if args.command == "activate":
            return _command_activate(args, store)
        if args.command == "pause":
            return _command_pause(args, store)
        if args.command == "resume":
            return _command_resume(args, store)
        if args.command == "status":
            return _print_runs(store, args.run_id)
        if args.command == "list":
            return _print_runs(store)
        raise AssertionError(f"unhandled command: {args.command}")
    except CLIError as exc:
        print(f"error: {exc}", file=sys.stderr)
        print(f"next action: {exc.next_action}", file=sys.stderr)
        return 2
    except (ContractError, StoreError, EventLogError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        print("next action: correct the named field or local run state and retry", file=sys.stderr)
        return 2


__all__ = ["DEFAULT_STORE", "build_parser", "main"]
