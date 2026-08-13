"""Small solo path proving that a Gauntlet run does not require a swarm."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from typing import Any, Callable, Mapping

from .adapters.guto import GutoAdapter
from .backlog import BacklogItem, Priority
from .checkpoint import CheckpointDecision, CheckpointManager
from .clock import Clock, Deadline, SystemClock
from .contracts import RunContract, RunState, RunStatus, canonical_json
from .evidence import EvidenceManifest
from .packages import WorkPackage
from .scheduler import Action, ScheduleDecision, choose_next
from .stop import RunOutcome, StopReason, finalize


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


Worker = Callable[[WorkPackage], WorkResult]
Verifier = Callable[[WorkResult], EvidenceManifest]
CheckpointObserver = Callable[
    [CheckpointDecision, EvidenceManifest, WorkResult], object | None
]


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
        if state.contract_hash != contract.contract_hash:
            raise ValueError("state does not match the current approved contract")

        context = ContextFingerprint.build(
            contract,
            artifacts=artifact_fingerprints,
            dependencies=dependency_fingerprints,
        )
        deadline = Deadline(
            started_at=self.clock.now() if started_at is None else started_at,
            budget_seconds=contract.budget_seconds,
        )
        remaining = int(deadline.remaining(self.clock))
        decision = choose_next([package], remaining_seconds=remaining)
        if decision.action is Action.FINALIZE:
            outcome = finalize(
                acceptance={criterion.id: _pending() for criterion in contract.criteria},
                reason=StopReason.TIME_BUDGET,
                resume_cursor=package.id,
                best_known_ref="state://no-candidate",
            )
            return SoloLoopResult(
                decision,
                None,
                None,
                (),
                outcome,
                LoopMetrics(0, 0, 0, ()),
                context,
            )

        work_phase = self.adapter.execution_name("work")
        verify_phase = self.adapter.execution_name("verify")
        result = worker(package)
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

        manifest = verifier(result)
        if manifest.input_revision != result.input_revision:
            raise ValueError("verifier evidence does not match work input revision")
        required = frozenset(package.acceptance_ids)
        checkpoint = self.checkpoints.consider(manifest, required_criteria=required)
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
            evidence_status = {
                criterion.id: manifest.status_for(criterion.id)
                for criterion in contract.criteria
            }
            outcome = finalize(
                acceptance=evidence_status,
                reason=StopReason.SATISFIED,
                resume_cursor="complete",
                best_known_ref=f"checkpoint://{result.input_revision}",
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
