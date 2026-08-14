from __future__ import annotations

import json
from pathlib import Path

from gauntlet_guto.cli import main
from gauntlet_guto.contracts import RunStatus
from gauntlet_guto.store import RunStore


def _definition(*, objective: str) -> dict[str, object]:
    return {
        "objective": objective,
        "criteria": [
            {
                "id": "criterion-1",
                "statement": "The focused test suite passes.",
                "proof_contract": {
                    "proof_type": "command",
                    "procedure": "python -m pytest -q tests/functional",
                    "success_condition": "exit code 0",
                },
            }
        ],
        "boundaries": {
            "in_scope": ["CLI definition workflow"],
            "out_of_scope": ["model calls"],
            "constraints": ["stdlib only"],
        },
    }


def _write_json(path: Path, value: object) -> Path:
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def _invoke(arguments: list[str], capsys) -> tuple[int, str, str]:
    exit_code = main(arguments)
    captured = capsys.readouterr()
    return exit_code, captured.out, captured.err


def test_f_def_002_start_define_approve_activates_exact_current_hash(
    tmp_path: Path, capsys
) -> None:
    store_root = tmp_path / "runs"
    request_file = tmp_path / "request.txt"
    request_verbatim = "Keep  every byte.\nIncluding this newline.\n"
    request_file.write_text(request_verbatim, encoding="utf-8")
    initial_definition = _write_json(
        tmp_path / "definition-v1.json",
        _definition(objective="Create the explicit definition workflow."),
    )
    amended_definition = _write_json(
        tmp_path / "definition-v2.json",
        _definition(objective="Create and prove the explicit definition workflow."),
    )

    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "start",
            "--run-id",
            "run-1",
            "--session-id",
            "session-1",
            "--request-file",
            str(request_file),
            "--definition",
            str(initial_definition),
        ],
        capsys,
    )
    assert code == 0
    assert stderr == ""
    started = json.loads(stdout)
    assert started["status"] == "DRAFT"

    store = RunStore(store_root)
    first_contract = store.load_contract("run-1")
    assert first_contract.request_verbatim == request_verbatim
    assert first_contract.version == 1
    assert store.load_state("run-1").status is RunStatus.DRAFT

    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "define",
            "run-1",
            "--definition",
            str(amended_definition),
        ],
        capsys,
    )
    assert code == 0
    assert stderr == ""
    defined = json.loads(stdout)
    current_contract = store.load_contract("run-1")
    assert current_contract.version == 2
    assert current_contract.contract_hash != first_contract.contract_hash
    assert defined["contract_hash"] == current_contract.contract_hash
    assert store.load_state("run-1").status is RunStatus.DRAFT

    code, _, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "approve",
            "run-1",
            "--hash",
            first_contract.contract_hash,
        ],
        capsys,
    )
    assert code == 2
    assert "contract_hash" in stderr
    assert "next action:" in stderr
    assert store.load_state("run-1").status is RunStatus.DRAFT

    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "approve",
            "run-1",
            "--hash",
            current_contract.contract_hash,
        ],
        capsys,
    )
    assert code == 0
    assert stderr == ""
    approved = json.loads(stdout)
    assert approved["status"] == "ACTIVE"
    assert approved["approved_hash"] == current_contract.contract_hash
    assert approved["approved_version"] == current_contract.version
    assert approved["approved_at"]
    approved_state = store.load_state("run-1")
    assert approved_state.status is RunStatus.ACTIVE
    assert approved_state.approved_hash == current_contract.contract_hash
    assert approved_state.approved_version == current_contract.version
    assert approved_state.approved_at == approved["approved_at"]

    code, stdout, stderr = _invoke(
        ["--store", str(store_root), "status", "run-1"], capsys
    )
    assert code == 0
    assert stderr == ""
    status = json.loads(stdout)
    assert status["approved_hash"] == current_contract.contract_hash
    assert status["approved_at"] == approved["approved_at"]
    assert [event.kind for event in store.read_events("run-1")] == [
        "contract.started",
        "contract.defined",
        "contract.approved",
    ]

    third_definition = _write_json(
        tmp_path / "definition-v3.json",
        _definition(objective="Create, prove, and document the definition workflow."),
    )
    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "define",
            "run-1",
            "--definition",
            str(third_definition),
        ],
        capsys,
    )
    assert code == 0
    assert stderr == ""
    invalidated = json.loads(stdout)
    assert invalidated["status"] == "DRAFT"
    assert invalidated["approved_at"] is None
    assert invalidated["approved_hash"] is None
    assert invalidated["approved_version"] is None
    invalidated_state = store.load_state("run-1")
    assert invalidated_state.approved_hash is None
    assert invalidated_state.approved_version is None
    assert invalidated_state.approved_at is None
    assert store.load_contract("run-1").version == 3


def test_q_def_002_error_names_criterion_field_and_next_action(
    tmp_path: Path, capsys
) -> None:
    store_root = tmp_path / "runs"
    invalid = _definition(objective="An invalid definition")
    criterion = invalid["criteria"][0]  # type: ignore[index]
    del criterion["proof_contract"]  # type: ignore[index]
    definition_file = _write_json(tmp_path / "invalid.json", invalid)

    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "start",
            "--run-id",
            "invalid-run",
            "--session-id",
            "session-1",
            "--request",
            "Preserve this verbatim.",
            "--definition",
            str(definition_file),
        ],
        capsys,
    )

    assert code == 2
    assert stdout == ""
    assert "criteria[0].proof_contract" in stderr
    assert "next action:" in stderr
    assert not store_root.exists()


def test_q_def_002_run_schema_requires_hash_budget_and_proof_contract() -> None:
    schema_path = Path(__file__).parents[2] / "schemas" / "run.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))

    assert schema["additionalProperties"] is False
    assert schema["properties"]["budget_seconds"]["const"] == 7200
    assert schema["properties"]["contract_hash"]["pattern"] == "^[0-9a-f]{64}$"
    criterion = schema["properties"]["criteria"]["items"]
    assert "proof_contract" in criterion["required"]
    assert set(criterion["properties"]["proof_contract"]["required"]) == {
        "proof_type",
        "procedure",
        "success_condition",
    }
