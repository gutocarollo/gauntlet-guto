from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from gauntlet_guto.contracts import Boundaries, Criterion, ProofContract, RunContract, RunStatus
from gauntlet_guto.events import (
    CrossRunEventError,
    CrossSessionEventError,
    Event,
    EventCollisionError,
    EventGapError,
)
from gauntlet_guto.store import RunStore, UnsafeManagedPathError


FIXED_TIME = datetime(2026, 8, 13, 18, 0, tzinfo=timezone.utc)


def _contract(run_id: str, session_id: str) -> RunContract:
    return RunContract(
        run_id=run_id,
        session_id=session_id,
        request_verbatim=f"verbatim request for {run_id}",
        objective=f"objective for {run_id}",
        criteria=(
            Criterion(
                id="criterion-1",
                statement="Persist the run",
                proof_contract=ProofContract(
                    proof_type="artifact",
                    procedure="inspect state.json",
                    success_condition="valid canonical JSON exists",
                ),
            ),
        ),
        boundaries=Boundaries(out_of_scope=("global ACTIVE singleton",)),
    )


def _snapshot(run_dir: Path) -> dict[str, bytes]:
    return {
        path.name: path.read_bytes()
        for path in sorted(run_dir.iterdir())
        if path.is_file() and not path.name.startswith(".")
    }


def test_f_def_001_two_drafts_create_independent_run_directories_and_states(
    tmp_path: Path,
) -> None:
    store = RunStore(tmp_path, clock=lambda: FIXED_TIME)

    first = store.create_draft(_contract("run-one", "session-one"))
    second = store.create_draft(_contract("run-two", "session-two"))

    assert store.list_run_ids() == ("run-one", "run-two")
    assert (tmp_path / "run-one" / "contract.json").is_file()
    assert (tmp_path / "run-two" / "contract.json").is_file()
    assert store.load_state("run-one") == first
    assert store.load_state("run-two") == second
    assert first.status is RunStatus.DRAFT
    assert second.status is RunStatus.DRAFT
    assert first.run_id != second.run_id

    first_contract = store.load_contract("run-one")
    second_contract = store.load_contract("run-two")
    store.approve_contract(
        "run-one",
        contract_hash=first_contract.contract_hash,
        contract_version=first_contract.version,
    )
    store.approve_contract(
        "run-two",
        contract_hash=second_contract.contract_hash,
        contract_version=second_contract.version,
    )

    assert store.load_state("run-one").status is RunStatus.ACTIVE
    assert store.load_state("run-two").status is RunStatus.ACTIVE
    assert not (tmp_path / "ACTIVE").exists()


def test_q_def_002_state_replacement_is_atomic_when_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = RunStore(tmp_path, clock=lambda: FIXED_TIME)
    contract = _contract("run-one", "session-one")
    store.create_draft(contract)
    original = store.approve_contract(
        "run-one",
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    state_path = tmp_path / "run-one" / "state.json"
    before = state_path.read_bytes()
    partial = replace(original, status=RunStatus.PARTIAL)

    def fail_replace(source: Path | str, destination: Path | str) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr("gauntlet_guto.store.os.replace", fail_replace)

    with pytest.raises(OSError, match="simulated replace failure"):
        store.save_state(partial)

    assert state_path.read_bytes() == before
    assert not tuple((tmp_path / "run-one").glob(".state.json.*.tmp"))


def test_r_def_001_invalid_identity_gap_and_collision_do_not_change_run_files(
    tmp_path: Path,
) -> None:
    store = RunStore(tmp_path, clock=lambda: FIXED_TIME)
    store.create_draft(_contract("run-one", "session-one"))
    store.create_draft(_contract("run-two", "session-two"))
    store.append_event(
        Event(
            run_id="run-one",
            session_id="session-one",
            seq=1,
            kind="draft.created",
            occurred_at="2026-08-13T18:00:00Z",
            payload={"contract_hash": store.load_contract("run-one").contract_hash},
        )
    )
    before = _snapshot(tmp_path / "run-one")

    invalid_events = (
        (
            CrossRunEventError,
            Event("run-two", "session-one", 2, "bad.run", "2026-08-13T18:00:01Z"),
        ),
        (
            CrossSessionEventError,
            Event("run-one", "session-two", 2, "bad.session", "2026-08-13T18:00:01Z"),
        ),
        (
            EventGapError,
            Event("run-one", "session-one", 3, "gap", "2026-08-13T18:00:01Z"),
        ),
        (
            EventCollisionError,
            Event("run-one", "session-one", 1, "collision", "2026-08-13T18:00:01Z"),
        ),
    )

    for error, event in invalid_events:
        with pytest.raises(error):
            store.append_event(event, run_id="run-one")
        assert _snapshot(tmp_path / "run-one") == before

    assert [event.seq for event in store.read_events("run-one")] == [1]


def test_r_def_002_symlinked_run_directory_is_rejected_without_external_mutation(
    tmp_path: Path,
) -> None:
    external_root = tmp_path / "external-runs"
    external_store = RunStore(external_root, clock=lambda: FIXED_TIME)
    external_state = external_store.create_draft(_contract("run-one", "session-one"))
    external_run = external_root / "run-one"
    before = _snapshot(external_run)

    managed_root = tmp_path / "repo" / ".gauntlet" / "runs"
    managed_root.mkdir(parents=True)
    (managed_root / "run-one").symlink_to(external_run, target_is_directory=True)
    store = RunStore(managed_root, clock=lambda: FIXED_TIME)

    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.load_state("run-one")
    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.save_state(replace(external_state, status=RunStatus.ACTIVE))
    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.append_event(
            Event(
                "run-one",
                "session-one",
                1,
                "must.not.escape",
                "2026-08-13T18:00:01Z",
            )
        )

    assert _snapshot(external_run) == before


def test_r_def_003_symlinked_managed_ancestor_is_rejected_before_creation(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    external = tmp_path / "external"
    external.mkdir()
    (repo / ".gauntlet").symlink_to(external, target_is_directory=True)
    store = RunStore(repo / ".gauntlet" / "runs", clock=lambda: FIXED_TIME)

    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.create_draft(_contract("run-one", "session-one"))

    assert tuple(external.iterdir()) == ()


def test_r_def_004_symlinked_store_root_is_rejected_before_creation(
    tmp_path: Path,
) -> None:
    repo_gauntlet = tmp_path / "repo" / ".gauntlet"
    repo_gauntlet.mkdir(parents=True)
    external = tmp_path / "external-root"
    external.mkdir()
    (repo_gauntlet / "runs").symlink_to(external, target_is_directory=True)
    store = RunStore(repo_gauntlet / "runs", clock=lambda: FIXED_TIME)

    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.create_draft(_contract("run-one", "session-one"))

    assert tuple(external.iterdir()) == ()
