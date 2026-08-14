from __future__ import annotations

from pathlib import Path

import pytest

from gauntlet_guto.adapters.guto import GutoAdapter


def test_discovers_three_cycle_supporting_skills(tmp_path: Path) -> None:
    for name in (
        "context-engineering",
        "idea-refine",
        "interview-me",
        "clarification-plan",
        "planning-and-task-breakdown",
        "repo-wiki-curator",
    ):
        skill = tmp_path / name / "SKILL.md"
        skill.parent.mkdir()
        skill.write_text(f"# {name}\n", encoding="utf-8")

    adapter = GutoAdapter.discover((tmp_path,))

    assert adapter.capability("context-engineering").available
    assert adapter.capability("planning-and-task-breakdown").path == (
        tmp_path / "planning-and-task-breakdown" / "SKILL.md"
    )


def test_unknown_supporting_capability_is_explicit() -> None:
    adapter = GutoAdapter.discover(())

    with pytest.raises(ValueError, match="unknown Guto capability"):
        adapter.capability("council")
