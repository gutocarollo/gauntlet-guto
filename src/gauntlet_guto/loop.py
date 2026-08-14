"""Small solo path proving that a Gauntlet run does not require a swarm."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any, Callable, Mapping
from weakref import WeakKeyDictionary

from .adapters.guto import GutoAdapter
from .backlog import BacklogItem, Priority
from .checkpoint import CheckpointDecision, CheckpointManager
from .clock import Clock, Deadline, SystemClock
from .contracts import RunContract, RunState, RunStatus, canonical_json
from .evidence import EvidenceManifest
from .packages import PackageStatus, WorkPackage
from .scheduler import Action, ScheduleDecision, choose_next
from .stop import RunOutcome, StopReason, before_action, finalize


@dataclass(frozen=True, slots=True)
class ContextFingerprint:
    value: str

    @classmethod
    def build(
        cls,
        contract: RunContract,
        *,
        artifacts: Mapping[str, str] | None = None,
        dependencies: Mapping[str, str] | None = None,
    ) -> ContextFingerprint:
        payload = {
            "contract_hash": contract.contract_hash,
            "artifacts": dict(artifacts or {}),
            "dependencies": dict(dependencies or {}),
        }
        return cls(hashlib.sha256(canonical_json(payload).encode()).hexdigest())

    def changed_from(self, previous: ContextFingerprint | None) -> bool:
        return previous is None or self.value != previous.value


@dataclass(frozen=True, slots=True)
class WorkResult:
    input_revision: str
    artifact_refs: tuple[str, ...]
    material_contract_change: bool = False
    note: str = ""

    def __post_init__(self) -> None:
        if not self.input_revision.strip():
            raise ValueError("input_revision must not be empty")


@dataclass(frozen=True, slots=True)
class LoopMetrics:
    spawn_count: int
    critic_count: int
    direct_actions: int
    phases: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SoloLoopResult:
    schedule: ScheduleDecision
    work: WorkResult | None
    checkpoint: CheckpointDecision | None
    repair_packages: tuple[WorkPackage, ...]
    outcome: RunOutcome | None
    metrics: LoopMetrics
    context_fingerprint: ContextFingerprint
    observer_result: object | None = None


Worker = Callable[[WorkPackage, float], WorkResult]
Verifier = Callable[[WorkResult, float], EvidenceManifest]
CheckpointObserver = Callable[
    [CheckpointDecision, EvidenceManifest, WorkResult], object | None
]


_DEADLINES_BY_MANAGER: WeakKeyDictionary[
    CheckpointManager, dict[str, Deadline]
] = WeakKeyDictionary()


class SoloLoop:
    def __init__(
        self,
        adapter: GutoAdapter,
        *,
        checkpoint_manager: CheckpointManager | None = None,
        clock: Clock | None = None,
        checkpoint_observer: CheckpointObserver | None = None,
    ) -> None:
        self.adapter = adapter
        self.checkpoints = checkpoint_manager or CheckpointManager()
        self.clock = clock or SystemClock()
        self.checkpoint_observer = checkpoint_observer
        self._deadline_by_run = _DEADLINES_BY_MANAGER.setdefault(self.checkpoints, {})

    def _deadline_for(
        self,
        contract: RunContract,
        *,
        started_at: float | None,
    ) -> Deadline:
        """Return the immutable budget anchor established by a run's first action."""

        deadline = self._deadline_by_run.get(contract.run_id)
        if deadline is None:
            deadline = Deadline(
                started_at=self.clock.now() if started_at is None else started_at,
                budget_seconds=contract.budget_seconds,
            )
            self._deadline_by_run[contract.run_id] = deadline
        elif started_at is not None and started_at != deadline.started_at:
            raise ValueError("started_at conflicts with the run's established deadline")
        return deadline

    def run(
        self,
        contract: RunContract,
        state: RunState,
        package: WorkPackage,
        *,
        worker: Worker,
        verifier: Verifier,
        started_at: float | None = None,
        previous_context: ContextFingerprint | None = None,
        artifact_fingerprints: Mapping[str, str] | None = None,
        dependency_fingerprints: Mapping[str, str] | None = None,
    ) -> SoloLoopResult:
        if state.status is not RunStatus.ACTIVE:
            raise ValueError("solo loop requires an ACTIVE approved state")
        if not state.approved_for(contract):
            raise ValueError(
                "solo loop requires persisted approval of the exact contract hash and version"
            )
        if package.status is not PackageStatus.READY:
            raise ValueError(
                f"solo loop requires a READY package; {package.id!r} is "
                f"{package.status.value}"
            )
        contract_criterion_ids = frozenset(
            criterion.id for criterion in contract.criteria
        )
        unknown_criteria = sorted(
            frozenset(package.acceptance_ids) - contract_criterion_ids
        )
        if unknown_criteria:
            raise ValueError(
                f"package {package.id!r} references criteria outside the approved "
                f"contract: {', '.join(unknown_criteria)}"
            )

        context = ContextFingerprint.build(
            contract,
            artifacts=artifact_fingerprints,
            dependencies=dependency_fingerprints,
        )
        deadline = self._deadline_for(contract, started_at=started_at)
        remaining = int(deadline.remaining(self.clock))
        decision = choose_next([package], remaining_seconds=remaining)
        if decision.action is Action.FINALIZE:
            return _time_budget_result(
                decision=decision,
                package=package,
                contract=contract,
                checkpoints=self.checkpoints,
                context=context,
                work=None,
                phases=(),
            )

        work_phase = self.adapter.execution_name("work")
        verify_phase = self.adapter.execution_name("verify")
        work_timeout = before_action(
            deadline, self.clock, requested_timeout=contract.budget_seconds
        )
        if work_timeout <= 0:
            return _time_budget_result(
                decision=decision,
                package=package,
                contract=contract,
                checkpoints=self.checkpoints,
                context=context,
                work=None,
                phases=(),
            )
        result = worker(package, work_timeout)
        if result.material_contract_change:
            backlog = BacklogItem(
                id=f"decision-{package.id}",
                summary="material contract change requires a new approval",
                evidence_ref=result.artifact_refs[0] if result.artifact_refs else "state://work-result",
                reason=result.note or "objective, criteria, boundary, or budget changed",
                priority=Priority.BLOCKING,
                resume_condition="approve the next version of the contract hash",
            )
            outcome = finalize(
                acceptance={criterion.id: _pending() for criterion in contract.criteria},
                reason=StopReason.BLOCKED_HUMAN_DECISION,
                backlog=(backlog,),
                resume_cursor=package.id,
                best_known_ref="state://pre-change",
            )
            return SoloLoopResult(
                decision,
                result,
                None,
                (),
                outcome,
                LoopMetrics(0, 0, 1, tuple(filter(None, (work_phase,)))),
                context,
            )

        verify_timeout = before_action(
            deadline, self.clock, requested_timeout=contract.budget_seconds
        )
        if verify_timeout <= 0:
            return _time_budget_result(
                decision=decision,
                package=package,
                contract=contract,
                checkpoints=self.checkpoints,
                context=context,
                work=result,
                phases=tuple(filter(None, (work_phase,))),
            )
        manifest = verifier(result, verify_timeout)
        if deadline.expired(self.clock):
            return _time_budget_result(
                decision=decision,
                package=package,
                contract=contract,
                checkpoints=self.checkpoints,
                context=context,
                work=result,
                phases=tuple(filter(None, (work_phase, verify_phase))),
            )
        if manifest.input_revision != result.input_revision:
            raise ValueError("verifier evidence does not match work input revision")
        required = frozenset(package.acceptance_ids)
        checkpoint = self.checkpoints.consider(
            manifest,
            required_criteria=required,
            run_id=contract.run_id,
            contract_hash=contract.contract_hash,
            package_id=package.id,
        )
        repairs = manifest.repair_packages()
        outcome = None
        observer_result: Any = None
        if checkpoint.accepted:
            if self.checkpoint_observer is not None:
                try:
                    observer_result = self.checkpoint_observer(
                        checkpoint, manifest, result
                    )
                except Exception:
                    # Derived telemetry/memory cannot invalidate current evidence.
                    observer_result = None
            evidence_status = self.checkpoints.current_acceptance(
                contract_criterion_ids,
                run_id=contract.run_id,
                contract_hash=contract.contract_hash,
                input_revision=result.input_revision,
            )
            if all(
                status is _passed() for status in evidence_status.values()
            ):
                outcome = finalize(
                    acceptance=evidence_status,
                    reason=StopReason.SATISFIED,
                    resume_cursor="complete",
                    best_known_ref=(
                        f"checkpoint://{contract.run_id}/{contract.contract_hash}/"
                        f"{result.input_revision}"
                    ),
                )
        phases = tuple(filter(None, (work_phase, verify_phase)))
        return SoloLoopResult(
            decision,
            result,
            checkpoint,
            repairs,
            outcome,
            LoopMetrics(0, 0, 1, phases),
            context,
            observer_result,
        )


def _pending():
    from .evidence import EvidenceStatus

    return EvidenceStatus.PENDING


def _passed():
    from .evidence import EvidenceStatus

    return EvidenceStatus.PASS


def _time_budget_result(
    *,
    decision: ScheduleDecision,
    package: WorkPackage,
    contract: RunContract,
    checkpoints: CheckpointManager,
    context: ContextFingerprint,
    work: WorkResult | None,
    phases: tuple[str, ...],
) -> SoloLoopResult:
    """Stop without accepting late evidence and retain any produced candidate."""

    criterion_ids = frozenset(criterion.id for criterion in contract.criteria)
    input_revision = (
        work.input_revision
        if work is not None
        else _best_known_revision(
            checkpoints,
            contract=contract,
            criterion_ids=criterion_ids,
        )
    )
    acceptance = (
        checkpoints.current_acceptance(
            criterion_ids,
            run_id=contract.run_id,
            contract_hash=contract.contract_hash,
            input_revision=input_revision,
        )
        if input_revision is not None
        else {criterion_id: _pending() for criterion_id in criterion_ids}
    )
    if work is not None and work.artifact_refs:
        best_known_ref = work.artifact_refs[0]
    elif input_revision is not None:
        best_known_ref = (
            f"checkpoint://{contract.run_id}/{contract.contract_hash}/"
            f"{input_revision}"
        )
    else:
        best_known_ref = "state://no-candidate"
    outcome = finalize(
        acceptance=acceptance,
        reason=StopReason.TIME_BUDGET,
        resume_cursor=package.id,
        best_known_ref=best_known_ref,
    )
    return SoloLoopResult(
        decision,
        work,
        None,
        (),
        outcome,
        LoopMetrics(0, 0, 1 if work is not None else 0, phases),
        context,
    )


def _best_known_revision(
    checkpoints: CheckpointManager,
    *,
    contract: RunContract,
    criterion_ids: frozenset[str],
) -> str | None:
    """Select the strongest accepted revision inside the exact run scope."""

    revisions = {
        checkpoint.input_revision
        for checkpoint in checkpoints.best_known_by_package(
            run_id=contract.run_id,
            contract_hash=contract.contract_hash,
        ).values()
    }
    if not revisions:
        return None

    def rank(input_revision: str) -> tuple[int, str]:
        acceptance = checkpoints.current_acceptance(
            criterion_ids,
            run_id=contract.run_id,
            contract_hash=contract.contract_hash,
            input_revision=input_revision,
        )
        return (
            sum(status is _passed() for status in acceptance.values()),
            input_revision,
        )

    return max(revisions, key=rank)
