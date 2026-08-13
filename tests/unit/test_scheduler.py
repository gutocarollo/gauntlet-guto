from __future__ import annotations

from gauntlet_guto.packages import Risk, WorkPackage
from gauntlet_guto.scheduler import Action, choose_next


def _package(package_id: str, **kwargs: object) -> WorkPackage:
    return WorkPackage(
        id=package_id,
        goal=f"complete {package_id}",
        acceptance_ids=(f"criterion-{package_id}",),
        **kwargs,
    )


def test_f_sch_001_small_package_uses_direct_then_can_be_verified() -> None:
    decision = choose_next([_package("small")], remaining_seconds=6_000)

    assert decision.action is Action.DIRECT
    assert decision.package_ids == ("small",)
    assert "criterion-small" in decision.expected_delta


def test_q_sch_001_same_state_and_clock_produce_same_decision() -> None:
    packages = [
        _package("later", estimated_seconds=120),
        _package("gap", estimated_seconds=300, hard_gap=True),
        _package("small", estimated_seconds=30),
    ]

    first = choose_next(packages, remaining_seconds=1_234, available_slots=8)
    second = choose_next(reversed(packages), remaining_seconds=1_234, available_slots=8)

    assert first == second
    assert first.package_ids == ("gap",)
    assert first.remaining_seconds == 1_234


def test_probe_precedes_direct_work_when_selected_package_has_probe() -> None:
    package = _package("uncertain", probe="python -m pytest -q")

    assert choose_next([package], remaining_seconds=60).action is Action.PROBE


def test_budget_exhaustion_finalizes_without_work() -> None:
    decision = choose_next([_package("work")], remaining_seconds=0)

    assert decision.action is Action.FINALIZE
    assert decision.package_ids == ()


def test_low_risk_does_not_change_direct_policy() -> None:
    package = _package("simple", risk=Risk.LOW)

    assert choose_next([package], remaining_seconds=60, available_slots=99).action is Action.DIRECT
