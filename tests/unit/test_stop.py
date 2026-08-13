from __future__ import annotations

from dataclasses import dataclass

import pytest

from gauntlet_guto.backlog import BacklogItem, Priority
from gauntlet_guto.clock import Deadline
from gauntlet_guto.evidence import EvidenceStatus
from gauntlet_guto.progress import NO_PROGRESS, ProgressDelta
from gauntlet_guto.stop import (
    NoProgressTracker,
    ProgressAction,
    RunOutcomeStatus,
    StopReason,
    before_action,
    finalize,
)


@dataclass
class FakeClock:
    value: float

    def now(self) -> float:
        return self.value


def test_f_stp_001_deadline_is_exact_and_green_criteria_satisfy() -> None:
    clock = FakeClock(100.0)
    deadline = Deadline(started_at=100.0)
    assert before_action(deadline, clock, 10_000) == 7_200

    clock.value = 7_299.999
    assert deadline.expired(clock) is False
    assert before_action(deadline, clock, 10) == pytest.approx(0.001)

    clock.value = 7_300.0
    assert deadline.expired(clock) is True
    assert before_action(deadline, clock, 10) == 0

    outcome = finalize(
        acceptance={"criterion": EvidenceStatus.PASS},
        reason=StopReason.SATISFIED,
        resume_cursor="done",
        best_known_ref="artifacts/best.json",
    )
    assert outcome.status is RunOutcomeStatus.SATISFIED


def test_first_no_progress_requires_alternative_and_second_stops() -> None:
    tracker = NoProgressTracker()

    assert tracker.observe(NO_PROGRESS, strategy="retry same command") is ProgressAction.ALTERNATIVE_REQUIRED
    assert tracker.is_material_alternative("inspect a different artifact") is True
    assert tracker.observe(NO_PROGRESS, strategy="inspect a different artifact") is ProgressAction.STOP
    assert tracker.consecutive == 2


def test_real_progress_resets_no_progress_counter() -> None:
    tracker = NoProgressTracker()
    tracker.observe(NO_PROGRESS, strategy="first")

    action = tracker.observe(ProgressDelta(new_evidence=1), strategy="probe")

    assert action is ProgressAction.CONTINUE
    assert tracker.consecutive == 0


def test_q_stp_001_partial_names_pending_backlog_drift_and_reason() -> None:
    drift = BacklogItem(
        id="BL-DRIFT-001",
        summary="portable Windows lock",
        evidence_ref="src/gauntlet_guto/store.py",
        reason="MVP target is macOS/Linux",
        priority=Priority.LOW,
        resume_condition="Windows becomes a supported target",
        drift=True,
    )
    outcome = finalize(
        acceptance={
            "passed": EvidenceStatus.PASS,
            "pending": EvidenceStatus.PENDING,
        },
        reason=StopReason.TIME_BUDGET,
        backlog=(drift,),
        resume_cursor="repair pending",
        best_known_ref="artifacts/best.json",
    )

    assert outcome.status is RunOutcomeStatus.PARTIAL
    assert outcome.reason is StopReason.TIME_BUDGET
    assert outcome.drift == (drift,)
    assert dict(outcome.acceptance)["pending"] is EvidenceStatus.PENDING


def test_satisfied_rejects_pending_criterion() -> None:
    with pytest.raises(ValueError, match="every acceptance"):
        finalize(
            acceptance={"pending": EvidenceStatus.PENDING},
            reason=StopReason.SATISFIED,
            resume_cursor="pending",
            best_known_ref="artifacts/best.json",
        )
