"""Pure root scheduling policy with no model call or orchestration graph."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from collections.abc import Mapping
from typing import Iterable

from .independence import IndependenceClaim, select_fanout
from .packages import PackageStatus, WorkPackage


class Action(StrEnum):
    PROBE = "PROBE"
    DIRECT = "DIRECT"
    RESUME = "RESUME"
    SPAWN = "SPAWN"
    VERIFY = "VERIFY"
    CRITIC = "CRITIC"
    FINALIZE = "FINALIZE"


@dataclass(frozen=True, slots=True)
class ScheduleDecision:
    action: Action
    package_ids: tuple[str, ...]
    reason: str
    remaining_seconds: int
    expected_delta: str
    join_required: bool = False


def _priority(package: WorkPackage) -> tuple[int, int, str]:
    return (0 if package.hard_gap else 1, package.estimated_seconds, package.id)


def choose_next(
    packages: Iterable[WorkPackage],
    *,
    remaining_seconds: int,
    available_slots: int = 1,
    fanout_claims: Mapping[str, IndependenceClaim] | None = None,
) -> ScheduleDecision:
    """Choose one cheap, useful next action.

    ``available_slots`` is recorded by callers but never creates work. Fan-out is
    an explicit later policy because it needs pairwise independence evidence.
    """

    if remaining_seconds <= 0:
        return ScheduleDecision(
            Action.FINALIZE,
            (),
            "time budget exhausted before the next action",
            max(0, remaining_seconds),
            "record TIME_BUDGET and preserve the resume cursor",
        )

    ready = sorted(
        (package for package in packages if package.status is PackageStatus.READY),
        key=_priority,
    )
    if not ready:
        return ScheduleDecision(
            Action.FINALIZE,
            (),
            "no ready package remains",
            remaining_seconds,
            "evaluate current acceptance evidence",
        )

    if fanout_claims and available_slots > 1:
        fanout = select_fanout(
            ready,
            fanout_claims,
            available_slots=available_slots,
            remaining_seconds=remaining_seconds,
        )
        if fanout.lane_count > 1:
            acceptance_ids = sorted(
                {
                    criterion_id
                    for package in ready
                    if package.id in fanout.package_ids
                    for criterion_id in package.acceptance_ids
                }
            )
            return ScheduleDecision(
                Action.SPAWN,
                fanout.package_ids,
                fanout.reason,
                remaining_seconds,
                f"parallel evidence for {','.join(acceptance_ids)} before join/verify",
                join_required=True,
            )

    selected = ready[0]
    action = Action.PROBE if selected.probe else Action.DIRECT
    reason = (
        f"selected {'hard gap' if selected.hard_gap else 'smallest ready package'} "
        f"{selected.id}; {available_slots} slot(s) available do not prove independence"
    )
    return ScheduleDecision(
        action,
        (selected.id,),
        reason,
        remaining_seconds,
        f"new evidence or completion for {','.join(selected.acceptance_ids)}",
    )
