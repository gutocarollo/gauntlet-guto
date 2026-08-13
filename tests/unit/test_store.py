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
from gauntlet_guto.store import RunStore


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

    store.save_state(replace(first, status=RunStatus.ACTIVE))
    store.save_state(replace(second, status=RunStatus.ACTIVE))

    assert store.load_state("run-one").status is RunStatus.ACTIVE
    assert store.load_state("run-two").status is RunStatus.ACTIVE
    assert not (tmp_path / "ACTIVE").exists()


def test_q_def_002_state_replacement_is_atomic_when_replace_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = RunStore(tmp_path, clock=lambda: FIXED_TIME)
    original = store.create_draft(_contract("run-one", "session-one"))
    state_path = tmp_path / "run-one" / "state.json"
    before = state_path.read_bytes()
    active = replace(original, status=RunStatus.ACTIVE)

    def fail_replace(source: Path | str, destination: Path | str) -> None:
        raise OSError("simulated replace failure")

    monkeypatch.setattr("gauntlet_guto.store.os.replace", fail_replace)

    with pytest.raises(OSError, match="simulated replace failure"):
        store.save_state(active)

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
