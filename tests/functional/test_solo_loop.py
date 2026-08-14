from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from gauntlet_guto.adapters.guto import GutoAdapter
from gauntlet_guto.checkpoint import CheckpointManager
from gauntlet_guto.contracts import Criterion, ProofContract, RunContract, RunStatus
from gauntlet_guto.evidence import EvidenceManifest, EvidenceRecord, EvidenceStatus, Producer
from gauntlet_guto.loop import ContextFingerprint, SoloLoop, WorkResult
from gauntlet_guto.packages import PackageStatus, WorkPackage
from gauntlet_guto.stop import RunOutcomeStatus, StopReason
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
    store.create_draft(contract)
    active = store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    package = WorkPackage(
        id="solo-package",
        goal="produce the deterministic artifact",
        acceptance_ids=("solo-criterion",),
    )
    return contract, active, package


def test_f_loop_001_solo_path_finishes_without_subagent_or_critic(tmp_path: Path) -> None:
    contract, state, package = _setup(tmp_path)
    adapter = GutoAdapter.discover((tmp_path / "no-external-skills",))

    def work(_: WorkPackage, timeout_seconds: float) -> WorkResult:
        assert timeout_seconds > 0
        return WorkResult("candidate-sha", ("artifacts/solo.txt",))

    def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
        assert timeout_seconds > 0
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


def test_package_cannot_reference_criterion_outside_approved_contract(
    tmp_path: Path,
) -> None:
    contract, state, _ = _setup(tmp_path)
    invalid_package = WorkPackage(
        id="invalid-package",
        goal="prove an unapproved criterion",
        acceptance_ids=("criterion-not-in-contract",),
    )
    worker_calls = 0
    verifier_calls = 0

    def work(_: WorkPackage, __: float) -> WorkResult:
        nonlocal worker_calls
        worker_calls += 1
        raise AssertionError("worker must not receive an invalid package")

    def verify(_: WorkResult, __: float) -> EvidenceManifest:
        nonlocal verifier_calls
        verifier_calls += 1
        raise AssertionError("verifier must not receive an invalid package")

    with pytest.raises(
        ValueError,
        match=(
            "package 'invalid-package' references criteria outside the approved "
            "contract: criterion-not-in-contract"
        ),
    ):
        SoloLoop(GutoAdapter.discover(())).run(
            contract,
            state,
            invalid_package,
            worker=work,
            verifier=verify,
        )

    assert worker_calls == 0
    assert verifier_calls == 0


@pytest.mark.parametrize(
    "status",
    (
        PackageStatus.PENDING,
        PackageStatus.RUNNING,
        PackageStatus.COMPLETED,
        PackageStatus.BLOCKED,
    ),
)
def test_solo_loop_rejects_non_ready_package_without_inventing_time_budget(
    tmp_path: Path,
    status: PackageStatus,
) -> None:
    contract, state, package = _setup(tmp_path)
    package = replace(package, status=status)

    with pytest.raises(
        ValueError,
        match=(
            rf"solo loop requires a READY package; {package.id!r} is "
            rf"{status.value}"
        ),
    ):
        SoloLoop(GutoAdapter.discover(())).run(
            contract,
            state,
            package,
            worker=lambda *_: (_ for _ in ()).throw(
                AssertionError("worker must not run")
            ),
            verifier=lambda *_: (_ for _ in ()).throw(
                AssertionError("verifier must not run")
            ),
        )


def test_failure_returns_hard_gap_repair_without_critic(tmp_path: Path) -> None:
    contract, state, package = _setup(tmp_path)
    adapter = GutoAdapter.discover(())

    def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
        assert timeout_seconds > 0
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
        worker=lambda _, timeout_seconds: WorkResult(
            "broken", ("artifacts/failure.xml",)
        ),
        verifier=verify,
    )

    assert result.outcome is None
    assert [item.id for item in result.repair_packages] == ["repair-solo-criterion"]
    assert result.metrics.critic_count == 0


class _AdvancingClock:
    def __init__(self, value: float) -> None:
        self.value = value

    def now(self) -> float:
        return self.value


def test_r_loop_001_budget_is_rechecked_before_verifier_and_preserves_work(
    tmp_path: Path,
) -> None:
    contract, state, package = _setup(tmp_path)
    clock = _AdvancingClock(0.0)
    verifier_calls = 0

    def work(_: WorkPackage, timeout_seconds: float) -> WorkResult:
        assert timeout_seconds == contract.budget_seconds
        clock.value = float(contract.budget_seconds)
        return WorkResult("candidate-at-deadline", ("artifacts/candidate.txt",))

    def verify(_: WorkResult, __: float) -> EvidenceManifest:
        nonlocal verifier_calls
        verifier_calls += 1
        raise AssertionError("verifier must not start after the hard deadline")

    result = SoloLoop(GutoAdapter.discover(()), clock=clock).run(
        contract,
        state,
        package,
        worker=work,
        verifier=verify,
        started_at=0.0,
    )

    assert verifier_calls == 0
    assert result.work is not None
    assert result.work.input_revision == "candidate-at-deadline"
    assert result.checkpoint is None
    assert result.outcome is not None
    assert result.outcome.reason is StopReason.TIME_BUDGET
    assert result.outcome.resume_cursor == package.id
    assert result.outcome.best_known_ref == "artifacts/candidate.txt"


def test_r_loop_001_worker_and_verifier_receive_only_remaining_budget(
    tmp_path: Path,
) -> None:
    contract, state, package = _setup(tmp_path)
    clock = _AdvancingClock(100.0)
    allowed: list[tuple[str, float]] = []

    def work(_: WorkPackage, timeout_seconds: float) -> WorkResult:
        allowed.append(("work", timeout_seconds))
        clock.value += 125.0
        return WorkResult("candidate-with-budget", ("artifacts/candidate.txt",))

    def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
        allowed.append(("verify", timeout_seconds))
        manifest = EvidenceManifest(result.input_revision)
        manifest.add(
            EvidenceRecord(
                criterion_id="solo-criterion",
                producer=Producer.COMMAND,
                invocation="bounded verifier",
                status=EvidenceStatus.PASS,
                artifact_ref="artifacts/bounded.xml",
                observed_at="2026-08-13T20:00:00Z",
                input_revision=result.input_revision,
            )
        )
        return manifest

    result = SoloLoop(GutoAdapter.discover(()), clock=clock).run(
        contract,
        state,
        package,
        worker=work,
        verifier=verify,
        started_at=100.0,
    )

    assert allowed == [
        ("work", float(contract.budget_seconds)),
        ("verify", float(contract.budget_seconds - 125)),
    ]
    assert result.outcome is not None
    assert result.outcome.reason is StopReason.SATISFIED


def test_r_loop_001_evidence_returned_after_deadline_is_not_checkpointed(
    tmp_path: Path,
) -> None:
    contract, state, package = _setup(tmp_path)
    clock = _AdvancingClock(0.0)

    def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
        assert timeout_seconds == contract.budget_seconds
        clock.value = float(contract.budget_seconds)
        manifest = EvidenceManifest(result.input_revision)
        manifest.add(
            EvidenceRecord(
                criterion_id="solo-criterion",
                producer=Producer.COMMAND,
                invocation="late verifier",
                status=EvidenceStatus.PASS,
                artifact_ref="artifacts/late.xml",
                observed_at="2026-08-13T20:00:00Z",
                input_revision=result.input_revision,
            )
        )
        return manifest

    result = SoloLoop(GutoAdapter.discover(()), clock=clock).run(
        contract,
        state,
        package,
        worker=lambda _, timeout_seconds: WorkResult(
            "late-candidate", ("artifacts/late.txt",)
        ),
        verifier=verify,
        started_at=0.0,
    )

    assert result.checkpoint is None
    assert result.outcome is not None
    assert result.outcome.reason is StopReason.TIME_BUDGET


def test_multi_criterion_run_checkpoints_each_package_before_finalizing(
    tmp_path: Path,
) -> None:
    contract = RunContract(
        run_id="multi-run",
        session_id="multi-session",
        request_verbatim="Prove two independent criteria.",
        objective="Complete both criteria",
        criteria=(
            Criterion(
                "criterion-a",
                "First proof passes",
                ProofContract("command", "prove a", "exit code zero"),
            ),
            Criterion(
                "criterion-b",
                "Second proof passes",
                ProofContract("command", "prove b", "exit code zero"),
            ),
        ),
    )
    store = RunStore(tmp_path / "runs")
    store.create_draft(contract)
    state = store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    manager = CheckpointManager()
    loop = SoloLoop(GutoAdapter.discover(()), checkpoint_manager=manager)

    def execute(criterion_id: str):
        package = WorkPackage(
            id=f"package-{criterion_id}",
            goal=f"prove {criterion_id}",
            acceptance_ids=(criterion_id,),
        )

        def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
            assert timeout_seconds > 0
            manifest = EvidenceManifest(result.input_revision)
            manifest.add(
                EvidenceRecord(
                    criterion_id=criterion_id,
                    producer=Producer.COMMAND,
                    invocation=f"prove {criterion_id}",
                    status=EvidenceStatus.PASS,
                    artifact_ref=f"artifacts/{criterion_id}.xml",
                    observed_at="2026-08-13T20:00:00Z",
                    input_revision=result.input_revision,
                )
            )
            return manifest

        return loop.run(
            contract,
            state,
            package,
            worker=lambda _, timeout_seconds: WorkResult(
                "shared-revision", (f"artifacts/{criterion_id}.txt",)
            ),
            verifier=verify,
        )

    first = execute("criterion-a")
    assert first.checkpoint is not None and first.checkpoint.accepted
    assert first.outcome is None

    second = execute("criterion-b")
    assert second.checkpoint is not None and second.checkpoint.accepted
    assert second.checkpoint.checkpoint is not None
    assert second.checkpoint.checkpoint.accepted_criteria == frozenset({"criterion-b"})
    assert set(
        manager.best_known_by_package(
            run_id=contract.run_id,
            contract_hash=contract.contract_hash,
        )
    ) == {
        "package-criterion-a",
        "package-criterion-b",
    }
    assert second.outcome is not None
    assert second.outcome.reason is StopReason.SATISFIED


def test_reused_manager_does_not_finalize_from_evidence_in_another_run(
    tmp_path: Path,
) -> None:
    criteria = (
        Criterion(
            "criterion-a",
            "First proof passes",
            ProofContract("command", "prove a", "exit code zero"),
        ),
        Criterion(
            "criterion-b",
            "Second proof passes",
            ProofContract("command", "prove b", "exit code zero"),
        ),
    )
    first_contract = RunContract(
        run_id="first-run",
        session_id="shared-session",
        request_verbatim="Prove both criteria in the first run.",
        objective="Complete the first run",
        criteria=criteria,
    )
    second_contract = RunContract(
        run_id="second-run",
        session_id="shared-session",
        request_verbatim="Prove both criteria in the second run.",
        objective="Complete the second run",
        criteria=criteria,
    )
    store = RunStore(tmp_path / "runs")
    store.create_draft(first_contract)
    first_state = store.approve_contract(
        first_contract.run_id,
        contract_hash=first_contract.contract_hash,
        contract_version=first_contract.version,
    )
    store.create_draft(second_contract)
    second_state = store.approve_contract(
        second_contract.run_id,
        contract_hash=second_contract.contract_hash,
        contract_version=second_contract.version,
    )
    manager = CheckpointManager()
    loop = SoloLoop(GutoAdapter.discover(()), checkpoint_manager=manager)

    def execute(
        contract: RunContract,
        state,
        criterion_id: str,
    ):
        package = WorkPackage(
            id=f"package-{criterion_id}",
            goal=f"prove {criterion_id}",
            acceptance_ids=(criterion_id,),
        )

        def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
            assert timeout_seconds > 0
            manifest = EvidenceManifest(result.input_revision)
            manifest.add(
                EvidenceRecord(
                    criterion_id=criterion_id,
                    producer=Producer.COMMAND,
                    invocation=f"prove {criterion_id}",
                    status=EvidenceStatus.PASS,
                    artifact_ref=f"artifacts/{contract.run_id}-{criterion_id}.xml",
                    observed_at="2026-08-13T20:00:00Z",
                    input_revision=result.input_revision,
                )
            )
            return manifest

        return loop.run(
            contract,
            state,
            package,
            worker=lambda _, timeout_seconds: WorkResult(
                "same-candidate-revision",
                (f"artifacts/{contract.run_id}-{criterion_id}.txt",),
            ),
            verifier=verify,
        )

    first = execute(first_contract, first_state, "criterion-a")
    second = execute(second_contract, second_state, "criterion-b")

    assert first.outcome is None
    assert second.checkpoint is not None and second.checkpoint.accepted
    assert second.outcome is None
    assert set(
        manager.best_known_by_package(
            run_id=first_contract.run_id,
            contract_hash=first_contract.contract_hash,
        )
    ) == {"package-criterion-a"}
    assert set(
        manager.best_known_by_package(
            run_id=second_contract.run_id,
            contract_hash=second_contract.contract_hash,
        )
    ) == {"package-criterion-b"}
    assert manager.current_acceptance(
        frozenset({"criterion-a", "criterion-b"}),
        run_id=second_contract.run_id,
        contract_hash=second_contract.contract_hash,
        input_revision="same-candidate-revision",
    ) == {
        "criterion-a": EvidenceStatus.PENDING,
        "criterion-b": EvidenceStatus.PASS,
    }


def test_reused_manager_does_not_finalize_from_pre_amendment_evidence(
    tmp_path: Path,
) -> None:
    criteria = (
        Criterion(
            "criterion-a",
            "First proof passes",
            ProofContract("command", "prove a", "exit code zero"),
        ),
        Criterion(
            "criterion-b",
            "Second proof passes",
            ProofContract("command", "prove b", "exit code zero"),
        ),
    )
    original = RunContract(
        run_id="amended-run",
        session_id="amended-session",
        request_verbatim="Prove both criteria.",
        objective="Complete the original contract",
        criteria=criteria,
    )
    amended = RunContract(
        run_id=original.run_id,
        session_id=original.session_id,
        request_verbatim=original.request_verbatim,
        objective="Complete the materially amended contract",
        criteria=criteria,
        version=2,
    )
    store = RunStore(tmp_path / "runs")
    store.create_draft(original)
    original_state = store.approve_contract(
        original.run_id,
        contract_hash=original.contract_hash,
        contract_version=original.version,
    )
    amended_state = replace(
        original_state,
        contract_hash=amended.contract_hash,
        contract_version=amended.version,
        approved_hash=amended.contract_hash,
        approved_version=amended.version,
    )
    manager = CheckpointManager()
    loop = SoloLoop(GutoAdapter.discover(()), checkpoint_manager=manager)

    def execute(contract: RunContract, state, criterion_id: str):
        package = WorkPackage(
            id=f"package-{criterion_id}",
            goal=f"prove {criterion_id}",
            acceptance_ids=(criterion_id,),
        )

        def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
            assert timeout_seconds > 0
            manifest = EvidenceManifest(result.input_revision)
            manifest.add(
                EvidenceRecord(
                    criterion_id=criterion_id,
                    producer=Producer.COMMAND,
                    invocation=f"prove {criterion_id}",
                    status=EvidenceStatus.PASS,
                    artifact_ref=f"artifacts/v{contract.version}-{criterion_id}.xml",
                    observed_at="2026-08-13T20:00:00Z",
                    input_revision=result.input_revision,
                )
            )
            return manifest

        return loop.run(
            contract,
            state,
            package,
            worker=lambda _, timeout_seconds: WorkResult(
                "same-candidate-revision",
                (f"artifacts/v{contract.version}-{criterion_id}.txt",),
            ),
            verifier=verify,
        )

    before_amendment = execute(original, original_state, "criterion-a")
    after_amendment = execute(amended, amended_state, "criterion-b")

    assert before_amendment.outcome is None
    assert after_amendment.checkpoint is not None
    assert after_amendment.checkpoint.accepted
    assert after_amendment.outcome is None
    assert set(
        manager.best_known_by_package(
            run_id=original.run_id,
            contract_hash=original.contract_hash,
        )
    ) == {"package-criterion-a"}
    assert set(
        manager.best_known_by_package(
            run_id=amended.run_id,
            contract_hash=amended.contract_hash,
        )
    ) == {"package-criterion-b"}
    assert manager.current_acceptance(
        frozenset({"criterion-a", "criterion-b"}),
        run_id=amended.run_id,
        contract_hash=amended.contract_hash,
        input_revision="same-candidate-revision",
    ) == {
        "criterion-a": EvidenceStatus.PENDING,
        "criterion-b": EvidenceStatus.PASS,
    }
