from __future__ import annotations

from pathlib import Path

from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.scheduler import Action, choose_next


ROOT = Path(__file__).parents[2]


def test_r_sch_001_slots_and_complexity_do_not_create_fanout_or_critic() -> None:
    complex_package = WorkPackage(
        id="complex",
        goal="handle a complex request",
        acceptance_ids=("criterion-complex",),
        metadata={"description": "very complex multi-agent-looking work"},
    )

    decision = choose_next(
        [complex_package],
        remaining_seconds=7_200,
        available_slots=64,
    )

    assert decision.action is Action.DIRECT
    assert decision.action not in {Action.SPAWN, Action.CRITIC}
    assert "do not prove independence" in decision.reason


def test_scheduler_source_contains_no_council_or_round_machine() -> None:
    source = (ROOT / "src/gauntlet_guto/scheduler.py").read_text().lower()

    assert "council" not in source
    assert "round_count" not in source
