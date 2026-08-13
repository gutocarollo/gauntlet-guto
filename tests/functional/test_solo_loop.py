from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from gauntlet_guto.adapters.guto import GutoAdapter
from gauntlet_guto.contracts import Criterion, ProofContract, RunContract, RunStatus
from gauntlet_guto.evidence import EvidenceManifest, EvidenceRecord, EvidenceStatus, Producer
from gauntlet_guto.loop import ContextFingerprint, SoloLoop, WorkResult
from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.stop import RunOutcomeStatus
from gauntlet_guto.store import RunStore


def _setup(tmp_path: Path):
    contract = RunContract(
        run_id="solo-run",
        session_id="solo-session",
        request_verbatim="Complete the solo criterion.",
        objective="Prove the solo path",
        criteria=(
            Criterion(
                "solo-criterion",
                "The deterministic proof passes",
                ProofContract("command", "pytest -q", "exit code zero"),
            ),
        ),
    )
    store = RunStore(
        tmp_path / "runs",
        clock=lambda: datetime(2026, 8, 13, 20, 0, tzinfo=timezone.utc),
    )
    draft = store.create_draft(contract)
    active = replace(draft, status=RunStatus.ACTIVE)
    store.save_state(active)
    package = WorkPackage(
        id="solo-package",
        goal="produce the deterministic artifact",
        acceptance_ids=("solo-criterion",),
    )
    return contract, active, package


def test_f_loop_001_solo_path_finishes_without_subagent_or_critic(tmp_path: Path) -> None:
    contract, state, package = _setup(tmp_path)
    adapter = GutoAdapter.discover((tmp_path / "no-external-skills",))

    def work(_: WorkPackage) -> WorkResult:
        return WorkResult("candidate-sha", ("artifacts/solo.txt",))

    def verify(result: WorkResult) -> EvidenceManifest:
        manifest = EvidenceManifest(result.input_revision)
        manifest.add(
            EvidenceRecord(
                criterion_id="solo-criterion",
                producer=Producer.COMMAND,
                invocation="pytest -q",
                status=EvidenceStatus.PASS,
                artifact_ref="artifacts/solo-junit.xml",
                observed_at="2026-08-13T20:00:00Z",
                input_revision=result.input_revision,
            )
        )
        return manifest

    outcome = SoloLoop(adapter).run(
        contract,
        state,
        package,
        worker=work,
        verifier=verify,
    )

    assert outcome.outcome is not None
    assert outcome.outcome.status is RunOutcomeStatus.SATISFIED
    assert outcome.metrics.spawn_count == outcome.metrics.critic_count == 0
    assert outcome.metrics.phases == ("native-work", "native-verify")
    assert outcome.checkpoint is not None and outcome.checkpoint.accepted


def test_q_loop_001_context_fingerprint_is_stable_until_tail_changes(tmp_path: Path) -> None:
    contract, _, _ = _setup(tmp_path)
    first = ContextFingerprint.build(
        contract,
        artifacts={"src/a.py": "sha-a"},
        dependencies={"pytest": "9.1.1"},
    )
    same = ContextFingerprint.build(
        contract,
        artifacts={"src/a.py": "sha-a"},
        dependencies={"pytest": "9.1.1"},
    )
    changed = ContextFingerprint.build(
        contract,
        artifacts={"src/a.py": "sha-b"},
        dependencies={"pytest": "9.1.1"},
    )

    assert same == first
    assert same.changed_from(first) is False
    assert changed.changed_from(first) is True


def test_failure_returns_hard_gap_repair_without_critic(tmp_path: Path) -> None:
    contract, state, package = _setup(tmp_path)
    adapter = GutoAdapter.discover(())

    def verify(result: WorkResult) -> EvidenceManifest:
        manifest = EvidenceManifest(result.input_revision)
        manifest.add(
            EvidenceRecord(
                criterion_id="solo-criterion",
                producer=Producer.COMMAND,
                invocation="pytest -q",
                status=EvidenceStatus.FAIL,
                artifact_ref="artifacts/failure.xml",
                observed_at="2026-08-13T20:00:00Z",
                input_revision=result.input_revision,
            )
        )
        return manifest

    result = SoloLoop(adapter).run(
        contract,
        state,
        package,
        worker=lambda _: WorkResult("broken", ("artifacts/failure.xml",)),
        verifier=verify,
    )

    assert result.outcome is None
    assert [item.id for item in result.repair_packages] == ["repair-solo-criterion"]
    assert result.metrics.critic_count == 0
