"""Bounded finalization without destructive recovery or automatic extra rounds."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Mapping

from .backlog import BacklogItem
from .clock import Clock, Deadline
from .evidence import EvidenceStatus
from .progress import ProgressDelta


class StopReason(StrEnum):
    SATISFIED = "SATISFIED"
    TIME_BUDGET = "TIME_BUDGET"
    NO_PROGRESS = "NO_PROGRESS"
    BLOCKED_EXTERNAL = "BLOCKED_EXTERNAL"
    BLOCKED_HUMAN_DECISION = "BLOCKED_HUMAN_DECISION"


class RunOutcomeStatus(StrEnum):
    SATISFIED = "SATISFIED"
    PARTIAL = "PARTIAL"
    STOPPED = "STOPPED"


class ProgressAction(StrEnum):
    CONTINUE = "CONTINUE"
    ALTERNATIVE_REQUIRED = "ALTERNATIVE_REQUIRED"
    STOP = "STOP"


@dataclass(slots=True)
class NoProgressTracker:
    consecutive: int = 0
    first_strategy: str | None = None

    def observe(self, delta: ProgressDelta, *, strategy: str) -> ProgressAction:
        if not strategy.strip():
            raise ValueError("strategy must not be empty")
        if delta.is_progress:
            self.consecutive = 0
            self.first_strategy = None
            return ProgressAction.CONTINUE
        self.consecutive += 1
        if self.consecutive == 1:
            self.first_strategy = strategy
            return ProgressAction.ALTERNATIVE_REQUIRED
        return ProgressAction.STOP

    def is_material_alternative(self, strategy: str) -> bool:
        return self.first_strategy is not None and strategy != self.first_strategy


@dataclass(frozen=True, slots=True)
class RunOutcome:
    status: RunOutcomeStatus
    reason: StopReason
    acceptance: tuple[tuple[str, EvidenceStatus], ...]
    backlog: tuple[BacklogItem, ...]
    drift: tuple[BacklogItem, ...]
    resume_cursor: str
    best_known_ref: str


def before_action(deadline: Deadline, clock: Clock, requested_timeout: float) -> float:
    """Return the only allowed timeout, or zero when work must not start."""

    return deadline.action_timeout(clock, requested_timeout)


def finalize(
    *,
    acceptance: Mapping[str, EvidenceStatus],
    reason: StopReason,
    backlog: tuple[BacklogItem, ...] = (),
    resume_cursor: str,
    best_known_ref: str,
) -> RunOutcome:
    if not resume_cursor.strip() or not best_known_ref.strip():
        raise ValueError("finalization requires resume cursor and best-known reference")
    all_green = bool(acceptance) and all(
        value is EvidenceStatus.PASS for value in acceptance.values()
    )
    if reason is StopReason.SATISFIED and not all_green:
        raise ValueError("SATISFIED requires every acceptance criterion to pass")
    status = (
        RunOutcomeStatus.SATISFIED
        if reason is StopReason.SATISFIED
        else RunOutcomeStatus.PARTIAL
        if any(value is EvidenceStatus.PASS for value in acceptance.values())
        else RunOutcomeStatus.STOPPED
    )
    drift = tuple(item for item in backlog if item.drift)
    return RunOutcome(
        status=status,
        reason=reason,
        acceptance=tuple(sorted(acceptance.items())),
        backlog=backlog,
        drift=drift,
        resume_cursor=resume_cursor,
        best_known_ref=best_known_ref,
    )
