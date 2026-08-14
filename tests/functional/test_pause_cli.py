from __future__ import annotations

import json

from gauntlet_guto.cli import main
from gauntlet_guto.contracts import Boundaries, Criterion, ProofContract, RunContract
from gauntlet_guto.store import RunStore


def test_pause_defaults_to_24h_and_requires_explicit_resume(tmp_path, capsys) -> None:
    store = RunStore(tmp_path / "runs")
    contract = RunContract(
        run_id="run-one",
        session_id="session-one",
        request_verbatim="run it",
        objective="prove pause",
        criteria=(Criterion("c1", "pause works", ProofContract("test", "pytest", "pass")),),
        boundaries=Boundaries(constraints=("do not delete commits",)),
    )
    store.create_draft(contract)

    assert main(["--store", str(store.root), "pause", "run-one", "--reason", "owner break"]) == 0
    paused = json.loads(capsys.readouterr().out)
    assert paused["status"] == "ACTIVE"
    assert paused["resume_after"] > paused["paused_at"]

    assert main(["--store", str(store.root), "resume", "run-one"]) == 0
    resumed = json.loads(capsys.readouterr().out)
    assert resumed == {"resumed": True, "run_id": "run-one"}
