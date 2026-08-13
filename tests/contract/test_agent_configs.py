from __future__ import annotations

from pathlib import Path
import tomllib

import pytest

from gauntlet_guto.agents.capsule import AgentCapsule
from gauntlet_guto.agents.registry import AgentDepthError, AgentRegistry
from gauntlet_guto.agents.roles import AgentRole


ROOT = Path(__file__).parents[2]


def _capsule() -> AgentCapsule:
    return AgentCapsule(
        run_id="run-1",
        session_id="session-1",
        role=AgentRole.SCOUT,
        scope_key="src/api",
        objective_key="objective-v1",
        rubric_key="rubric-v1",
        finding_set=(),
        ownership=(),
        criterion_ids=("criterion-api",),
        artifact_refs=("tasks/plan.md",),
        return_schema=("summary", "artifact_refs", "gaps"),
    )


def test_r_par_001_scout_and_builder_configs_have_no_model_pin() -> None:
    expected = {
        "gauntlet-scout.toml": "read-only",
        "gauntlet-builder.toml": "workspace-write",
    }
    for filename, sandbox in expected.items():
        path = ROOT / ".codex" / "agents" / filename
        payload = tomllib.loads(path.read_text(encoding="utf-8"))
        rendered = path.read_text(encoding="utf-8").lower()

        assert payload["sandbox_mode"] == sandbox
        assert "model" not in payload
        assert "model_reasoning_effort" not in payload
        assert "spawn" in payload["developer_instructions"].lower()
        assert "council" not in rendered


def test_r_par_001_dispatcher_rejects_child_spawning_a_child() -> None:
    with pytest.raises(AgentDepthError, match="child cannot dispatch child"):
        AgentRegistry().dispatch(
            _capsule(), specialist_required=True, requester_depth=1
        )
