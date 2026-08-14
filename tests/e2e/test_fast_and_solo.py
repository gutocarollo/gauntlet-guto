from __future__ import annotations

from dataclasses import replace
import hashlib
import json
from pathlib import Path

from gauntlet_guto.adapters.guto import GutoAdapter
from gauntlet_guto.cli import main
from gauntlet_guto.contracts import RunStatus
from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
)
from gauntlet_guto.hook_runtime import activate_session, handle_user_prompt
from gauntlet_guto.loop import SoloLoop, WorkResult
from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.scheduler import Action
from gauntlet_guto.stop import RunOutcomeStatus, StopReason
from gauntlet_guto.store import RunStore


def _event(repo: Path, session_id: str, prompt: str) -> dict[str, str]:
    return {
        "session_id": session_id,
        "cwd": str(repo),
        "hook_event_name": "UserPromptSubmit",
        "prompt": prompt,
    }


def _invoke(arguments: list[str], capsys) -> tuple[int, str, str]:
    exit_code = main(arguments)
    captured = capsys.readouterr()
    return exit_code, captured.out, captured.err


def test_f_e2e_001_ordinary_prompt_leaves_gauntlet_entirely_inert(
    tmp_path: Path,
) -> None:
    """J0: an ordinary prompt neither activates nor persists the runtime."""

    repo = tmp_path / "ordinary-repository"
    repo.mkdir()
    before = tuple(repo.iterdir())

    output = handle_user_prompt(
        _event(repo, "ordinary-session", "Explain this function in one paragraph.")
    )

    assert output is None
    assert tuple(repo.iterdir()) == before == ()
    assert not (repo / ".gauntlet").exists()


def test_f_e2e_002_approved_definition_runs_solo_with_real_artifact(
    tmp_path: Path,
    capsys,
) -> None:
    """J1 + J2: explicit definition -> exact approval -> direct proof -> satisfied."""

    repo = tmp_path / "solo-repository"
    repo.mkdir()
    session_id = "solo-e2e-session"
    run_id = "solo-e2e-run"
    request = "$gauntlet-guto build one bounded deterministic artifact"
    bootstrap = handle_user_prompt(_event(repo, session_id, request))
    assert bootstrap is not None

    definition = {
        "objective": "Create and prove one deterministic text artifact.",
        "criteria": [
            {
                "id": "artifact-content",
                "statement": "The artifact contains the exact approved payload.",
                "proof_contract": {
                    "proof_type": "artifact",
                    "procedure": "read artifacts/solo-proof.txt",
                    "success_condition": "content equals gauntlet solo proof followed by newline",
                },
            }
        ],
        "boundaries": {
            "in_scope": ["one local text artifact"],
            "out_of_scope": ["network calls", "subagents", "critics"],
            "constraints": ["deterministic core only"],
        },
    }
    definition_path = repo / "definition.json"
    definition_path.write_text(json.dumps(definition), encoding="utf-8")
    store_root = repo / ".gauntlet" / "runs"

    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "start",
            "--run-id",
            run_id,
            "--session-id",
            session_id,
            "--request",
            request,
            "--definition",
            str(definition_path),
        ],
        capsys,
    )
    assert code == 0
    assert stderr == ""
    assert json.loads(stdout)["status"] == "DRAFT"

    store = RunStore(store_root)
    contract = store.load_contract(run_id)
    code, stdout, stderr = _invoke(
        [
            "--store",
            str(store_root),
            "approve",
            run_id,
            "--hash",
            contract.contract_hash,
        ],
        capsys,
    )
    assert code == 0
    assert stderr == ""
    assert json.loads(stdout)["approved_hash"] == contract.contract_hash
    state = store.load_state(run_id)
    assert state.status is RunStatus.ACTIVE

    activation = activate_session(
        repo,
        run_id=run_id,
        active_session_id=session_id,
        repository_identity="gutocarollo/gauntlet-guto-e2e",
    )
    assert activation.run_binding.run_id == run_id

    artifact = repo / "artifacts" / "solo-proof.txt"
    work_calls = 0
    verify_calls = 0

    def work(_: WorkPackage, timeout_seconds: float) -> WorkResult:
        nonlocal work_calls
        assert timeout_seconds > 0
        work_calls += 1
        artifact.parent.mkdir(parents=True, exist_ok=True)
        artifact.write_text("gauntlet solo proof\n", encoding="utf-8")
        revision = hashlib.sha256(artifact.read_bytes()).hexdigest()
        return WorkResult(revision, (str(artifact.relative_to(repo)),))

    def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
        nonlocal verify_calls
        assert timeout_seconds > 0
        verify_calls += 1
        observed = artifact.read_text(encoding="utf-8")
        manifest = EvidenceManifest(result.input_revision)
        manifest.add(
            EvidenceRecord(
                criterion_id="artifact-content",
                producer=Producer.ARTIFACT,
                invocation="read artifacts/solo-proof.txt",
                status=(
                    EvidenceStatus.PASS
                    if observed == "gauntlet solo proof\n"
                    else EvidenceStatus.FAIL
                ),
                artifact_ref=str(artifact.relative_to(repo)),
                observed_at="2026-08-13T21:00:00Z",
                input_revision=result.input_revision,
            )
        )
        return manifest

    package = WorkPackage(
        id="write-solo-artifact",
        goal="write the approved artifact payload",
        acceptance_ids=("artifact-content",),
    )
    result = SoloLoop(GutoAdapter.discover(())).run(
        contract,
        state,
        package,
        worker=work,
        verifier=verify,
    )

    assert result.schedule.action is Action.DIRECT
    assert work_calls == verify_calls == 1
    assert artifact.read_bytes() == b"gauntlet solo proof\n"
    assert result.checkpoint is not None and result.checkpoint.accepted
    assert result.outcome is not None
    assert result.outcome.status is RunOutcomeStatus.SATISFIED
    assert result.outcome.reason is StopReason.SATISFIED
    assert result.metrics.spawn_count == 0
    assert result.metrics.critic_count == 0
    assert result.metrics.direct_actions == 1

    store.save_state(
        replace(
            state,
            status=RunStatus.SATISFIED,
            updated_at="2026-08-13T21:00:01Z",
        )
    )
    assert store.load_state(run_id).status is RunStatus.SATISFIED
