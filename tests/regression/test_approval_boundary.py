from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path

import pytest

from gauntlet_guto.adapters.guto import GutoAdapter
from gauntlet_guto.cli import main
from gauntlet_guto.contracts import Criterion, ProofContract, RunContract, RunStatus
from gauntlet_guto.hook_runtime import HookBindingError, activate_session
from gauntlet_guto.loop import SoloLoop
from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.store import RunStore, StoreError


FIXED_TIME = datetime(2026, 8, 13, 20, 0, tzinfo=timezone.utc)


def _contract() -> RunContract:
    return RunContract(
        run_id="approval-run",
        session_id="definition-session",
        request_verbatim="$gauntlet-guto execute only after approval",
        objective="Prove the exact approved contract.",
        criteria=(
            Criterion(
                "criterion-one",
                "The approval boundary is enforced.",
                ProofContract("command", "pytest -q", "exit code zero"),
            ),
        ),
    )


def test_q_app_001_state_schema_makes_approval_durable_and_conditional() -> None:
    schema = json.loads(
        (Path(__file__).parents[2] / "schemas" / "state.schema.json").read_text(
            encoding="utf-8"
        )
    )

    assert {"approved_hash", "approved_version", "approved_at"} <= set(
        schema["required"]
    )
    conditional = schema["allOf"][0]
    assert conditional["if"]["properties"]["status"]["const"] == "DRAFT"
    assert conditional["then"]["properties"]["approved_hash"]["const"] is None
    assert conditional["else"]["properties"]["approved_hash"]["type"] == "string"


def test_f_app_001_normal_state_save_cannot_fabricate_active(tmp_path: Path) -> None:
    store = RunStore(tmp_path / "runs", clock=lambda: FIXED_TIME)
    draft = store.create_draft(_contract())

    with pytest.raises(StoreError, match="approv"):
        store.save_state(replace(draft, status=RunStatus.ACTIVE))

    assert store.load_state("approval-run").status is RunStatus.DRAFT


def test_f_app_002_store_approval_persists_hash_version_timestamp_and_receipt(
    tmp_path: Path,
) -> None:
    store = RunStore(tmp_path / "runs", clock=lambda: FIXED_TIME)
    contract = _contract()
    store.create_draft(contract)

    approved = store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )

    assert approved.status is RunStatus.ACTIVE
    assert approved.approved_hash == contract.contract_hash
    assert approved.approved_version == contract.version
    assert approved.approved_at == "2026-08-13T20:00:00Z"
    assert [event.kind for event in store.read_events(contract.run_id)] == [
        "contract.approved"
    ]


@pytest.mark.parametrize(
    "terminal_status",
    [RunStatus.PARTIAL, RunStatus.STOPPED, RunStatus.SATISFIED],
)
def test_r_app_001_non_draft_statuses_preserve_the_exact_approval(
    tmp_path: Path, terminal_status: RunStatus
) -> None:
    store = RunStore(tmp_path / "runs", clock=lambda: FIXED_TIME)
    contract = _contract()
    store.create_draft(contract)
    approved = store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )

    store.save_state(replace(approved, status=terminal_status))
    persisted = store.load_state(contract.run_id)

    assert persisted.status is terminal_status
    assert persisted.approved_hash == contract.contract_hash
    assert persisted.approved_version == contract.version
    assert persisted.approved_at == approved.approved_at


@pytest.mark.parametrize(
    "terminal_status",
    [RunStatus.PARTIAL, RunStatus.STOPPED, RunStatus.SATISFIED],
)
def test_r_app_002_cli_status_keeps_the_terminal_approval_receipt(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    terminal_status: RunStatus,
) -> None:
    store_root = tmp_path / "runs"
    store = RunStore(store_root, clock=lambda: FIXED_TIME)
    contract = _contract()
    store.create_draft(contract)
    approved = store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    store.save_state(replace(approved, status=terminal_status))

    assert main(["--store", str(store_root), "status", contract.run_id]) == 0
    output = json.loads(capsys.readouterr().out)

    assert output["status"] == terminal_status.value
    assert output["approved_hash"] == contract.contract_hash
    assert output["approved_version"] == contract.version
    assert output["approved_at"] == approved.approved_at


def test_f_app_003_solo_loop_rejects_active_state_without_matching_approval(
    tmp_path: Path,
) -> None:
    contract = _contract()
    store = RunStore(tmp_path / "runs", clock=lambda: FIXED_TIME)
    draft = store.create_draft(contract)
    forged = replace(
        draft,
        status=RunStatus.ACTIVE,
        approved_hash="0" * 64,
        approved_version=contract.version,
        approved_at="2026-08-13T20:00:00Z",
    )
    package = WorkPackage(
        id="approval-package",
        goal="must never execute",
        acceptance_ids=("criterion-one",),
    )

    with pytest.raises(ValueError, match="approv"):
        SoloLoop(GutoAdapter.discover(())).run(
            contract,
            forged,
            package,
            worker=lambda *_: pytest.fail("worker executed without approval"),
            verifier=lambda *_: pytest.fail("verifier executed without approval"),
        )


def test_f_app_004_hook_rejects_manually_forged_active_status(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    store = RunStore(repo / ".gauntlet" / "runs", clock=lambda: FIXED_TIME)
    contract = _contract()
    draft = store.create_draft(contract)
    state_path = store.run_dir(contract.run_id) / RunStore.STATE_FILE
    forged = {
        **draft.to_dict(),
        "status": RunStatus.ACTIVE.value,
        "approved_hash": "0" * 64,
        "approved_version": contract.version,
        "approved_at": "2026-08-13T20:00:00Z",
    }
    state_path.write_text(json.dumps(forged), encoding="utf-8")

    with pytest.raises(HookBindingError, match="approv"):
        activate_session(
            repo,
            run_id=contract.run_id,
            active_session_id="codex-session",
        )
