from __future__ import annotations

from gauntlet_guto.adapters.guto import GutoAdapter
from gauntlet_guto.checkpoint import CheckpointManager
from gauntlet_guto.contracts import (
    Criterion,
    ProofContract,
    RunContract,
    RunState,
    RunStatus,
)
from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
)
from gauntlet_guto.loop import SoloLoop, WorkResult
from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.stop import RunOutcomeStatus, StopReason


class _AdvancingClock:
    def __init__(self, value: float = 0.0) -> None:
        self.value = value

    def now(self) -> float:
        return self.value


def _active_run() -> tuple[RunContract, RunState]:
    contract = RunContract(
        run_id="budget-anchor-run",
        session_id="budget-anchor-session",
        request_verbatim="Complete two packages within one run budget.",
        objective="Prove that packages share one deadline",
        criteria=(
            Criterion(
                "criterion-a",
                "Package A passes",
                ProofContract("command", "prove a", "exit code zero"),
            ),
            Criterion(
                "criterion-b",
                "Package B passes",
                ProofContract("command", "prove b", "exit code zero"),
            ),
        ),
    )
    state = RunState(
        run_id=contract.run_id,
        session_id=contract.session_id,
        status=RunStatus.ACTIVE,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
        created_at="2026-08-13T20:00:00Z",
        updated_at="2026-08-13T20:00:00Z",
        approved_hash=contract.contract_hash,
        approved_version=contract.version,
        approved_at="2026-08-13T20:00:00Z",
    )
    return contract, state


def _package(criterion_id: str) -> WorkPackage:
    return WorkPackage(
        id=f"package-{criterion_id}",
        goal=f"prove {criterion_id}",
        acceptance_ids=(criterion_id,),
    )


def _passing_manifest(result: WorkResult, criterion_id: str) -> EvidenceManifest:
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


def test_f_budget_anchor_is_shared_by_all_packages_in_the_run() -> None:
    contract, state = _active_run()
    clock = _AdvancingClock()
    manager = CheckpointManager()
    first_loop = SoloLoop(
        GutoAdapter.discover(()), checkpoint_manager=manager, clock=clock
    )
    allowances: list[tuple[str, float]] = []

    def first_work(_: WorkPackage, allowance: float) -> WorkResult:
        allowances.append(("first-work", allowance))
        clock.value = 100.0
        return WorkResult("shared-revision", ("artifacts/a.txt",))

    def first_verify(result: WorkResult, allowance: float) -> EvidenceManifest:
        allowances.append(("first-verify", allowance))
        return _passing_manifest(result, "criterion-a")

    def second_work(_: WorkPackage, allowance: float) -> WorkResult:
        allowances.append(("second-work", allowance))
        return WorkResult("shared-revision", ("artifacts/b.txt",))

    def second_verify(result: WorkResult, allowance: float) -> EvidenceManifest:
        allowances.append(("second-verify", allowance))
        return _passing_manifest(result, "criterion-b")

    first = first_loop.run(
        contract,
        state,
        _package("criterion-a"),
        worker=first_work,
        verifier=first_verify,
    )
    restarted_loop = SoloLoop(
        GutoAdapter.discover(()), checkpoint_manager=manager, clock=clock
    )
    second = restarted_loop.run(
        contract,
        state,
        _package("criterion-b"),
        worker=second_work,
        verifier=second_verify,
    )

    assert first.outcome is None
    assert second.outcome is not None
    assert second.outcome.reason is StopReason.SATISFIED
    assert allowances == [
        ("first-work", 7_200.0),
        ("first-verify", 7_100.0),
        ("second-work", 7_100.0),
        ("second-verify", 7_100.0),
    ]


def test_r_budget_exhaustion_cannot_be_reset_by_starting_the_next_package() -> None:
    contract, state = _active_run()
    clock = _AdvancingClock()
    loop = SoloLoop(GutoAdapter.discover(()), clock=clock)

    def first_work(_: WorkPackage, allowance: float) -> WorkResult:
        clock.value = allowance - 1.0
        return WorkResult("shared-revision", ("artifacts/a.txt",))

    first = loop.run(
        contract,
        state,
        _package("criterion-a"),
        worker=first_work,
        verifier=lambda result, _: _passing_manifest(result, "criterion-a"),
    )
    clock.value = float(contract.budget_seconds)
    second_worker_calls = 0

    def forbidden_worker(_: WorkPackage, __: float) -> WorkResult:
        nonlocal second_worker_calls
        second_worker_calls += 1
        raise AssertionError("a new package must not reopen an exhausted run budget")

    second = loop.run(
        contract,
        state,
        _package("criterion-b"),
        worker=forbidden_worker,
        verifier=lambda result, _: _passing_manifest(result, "criterion-b"),
    )

    assert first.outcome is None
    assert second_worker_calls == 0
    assert second.outcome is not None
    assert second.outcome.status is RunOutcomeStatus.PARTIAL
    assert second.outcome.reason is StopReason.TIME_BUDGET
    assert second.outcome.resume_cursor == "package-criterion-b"
    assert dict(second.outcome.acceptance) == {
        "criterion-a": EvidenceStatus.PASS,
        "criterion-b": EvidenceStatus.PENDING,
    }
    assert second.outcome.best_known_ref == (
        f"checkpoint://{contract.run_id}/{contract.contract_hash}/shared-revision"
    )


def test_q_new_manager_rehydrates_the_original_anchor_explicitly() -> None:
    contract, state = _active_run()
    clock = _AdvancingClock(100.0)
    loop = SoloLoop(GutoAdapter.discover(()), clock=clock)
    observed_allowance = 0.0

    def work(_: WorkPackage, allowance: float) -> WorkResult:
        nonlocal observed_allowance
        observed_allowance = allowance
        return WorkResult("resumed-revision", ("artifacts/resumed.txt",))

    result = loop.run(
        contract,
        state,
        _package("criterion-a"),
        worker=work,
        verifier=lambda work_result, _: _passing_manifest(
            work_result, "criterion-a"
        ),
        started_at=0.0,
    )

    assert observed_allowance == 7_100.0
    assert result.checkpoint is not None and result.checkpoint.accepted


def test_r_established_anchor_rejects_conflicting_started_at() -> None:
    contract, state = _active_run()
    clock = _AdvancingClock(100.0)
    loop = SoloLoop(GutoAdapter.discover(()), clock=clock)

    loop.run(
        contract,
        state,
        _package("criterion-a"),
        worker=lambda _, __: WorkResult("shared-revision", ("artifacts/a.txt",)),
        verifier=lambda result, _: _passing_manifest(result, "criterion-a"),
        started_at=0.0,
    )

    try:
        loop.run(
            contract,
            state,
            _package("criterion-b"),
            worker=lambda _, __: WorkResult(
                "shared-revision", ("artifacts/b.txt",)
            ),
            verifier=lambda result, _: _passing_manifest(result, "criterion-b"),
            started_at=50.0,
        )
    except ValueError as error:
        assert str(error) == "started_at conflicts with the run's established deadline"
    else:
        raise AssertionError("a conflicting anchor must not reset the run budget")
