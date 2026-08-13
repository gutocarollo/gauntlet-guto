from __future__ import annotations

import json

import pytest

from gauntlet_guto.agents.capsule import AgentCapsule
from gauntlet_guto.agents.registry import (
    AgentDepthError,
    AgentRegistry,
    AgentStatus,
    DispatchAction,
    LeaseMismatchError,
)
from gauntlet_guto.agents.roles import AgentRole


def _capsule(**changes: object) -> AgentCapsule:
    values: dict[str, object] = {
        "run_id": "run-1",
        "session_id": "session-1",
        "role": AgentRole.BUILDER,
        "scope_key": "src/payments",
        "objective_key": "objective-v1",
        "rubric_key": "rubric-v1",
        "finding_set": (),
        "ownership": ("src/payments/**",),
        "criterion_ids": ("criterion-payments",),
        "artifact_refs": ("artifacts/context/payments.json",),
        "return_schema": ("summary", "artifact_refs", "gaps", "next_action"),
    }
    values.update(changes)
    return AgentCapsule(**values)  # type: ignore[arg-type]


def test_f_agt_001_compatible_continuation_resumes_without_new_spawn() -> None:
    registry = AgentRegistry()
    capsule = _capsule()

    initial = registry.dispatch(capsule, specialist_required=True)
    assert initial.action is DispatchAction.SPAWN
    assert initial.agent_id is None

    registry.register_spawn("agent-real-42", capsule, now="2026-08-13T12:00:00Z")
    lease = registry.lease(
        "agent-real-42", package_id="package-payments", now="2026-08-13T12:00:01Z"
    )
    registry.release(lease, now="2026-08-13T12:01:00Z")

    resumed = registry.dispatch(capsule, specialist_required=True)
    assert resumed.action is DispatchAction.RESUME
    assert resumed.agent_id == "agent-real-42"
    assert registry.spawn_count == 1

    changed_objective = registry.dispatch(
        _capsule(objective_key="objective-v2"), specialist_required=True
    )
    changed_rubric = registry.dispatch(
        _capsule(rubric_key="rubric-v2"), specialist_required=True
    )
    assert changed_objective.action is DispatchAction.SPAWN
    assert changed_rubric.action is DispatchAction.SPAWN
    assert registry.spawn_count == 1


def test_q_agt_001_record_is_small_structured_metadata_not_transcript() -> None:
    registry = AgentRegistry()
    record = registry.register_spawn(
        "agent-real-42", _capsule(), now="2026-08-13T12:00:00Z"
    )
    payload = record.to_dict()
    encoded = json.dumps(payload, sort_keys=True)

    assert payload["role"] == "builder"
    assert payload["ownership"] == ["src/payments/**"]
    assert payload["artifact_refs"] == ["artifacts/context/payments.json"]
    assert payload["status"] == "idle"
    assert payload["created_at"] == "2026-08-13T12:00:00Z"
    assert payload["updated_at"] == "2026-08-13T12:00:00Z"
    assert "transcript" not in encoded.lower()
    assert len(encoded.encode("utf-8")) < 4_096


def test_r_agt_001_release_and_termination_target_the_exact_agent_lease() -> None:
    registry = AgentRegistry()
    registry.register_spawn("agent-a", _capsule(), now="2026-08-13T12:00:00Z")
    registry.register_spawn(
        "agent-b",
        _capsule(scope_key="src/search", ownership=("src/search/**",)),
        now="2026-08-13T12:00:00Z",
    )
    lease_a = registry.lease(
        "agent-a", package_id="package-a", now="2026-08-13T12:00:01Z"
    )
    lease_b = registry.lease(
        "agent-b", package_id="package-b", now="2026-08-13T12:00:01Z"
    )

    registry.terminate("agent-a", now="2026-08-13T12:02:00Z")

    assert registry.get("agent-a").status is AgentStatus.TERMINATED
    assert registry.get("agent-a").lease_package_id is None
    assert registry.get("agent-b").status is AgentStatus.LEASED
    assert registry.get("agent-b").lease_package_id == "package-b"
    with pytest.raises(LeaseMismatchError):
        registry.release(lease_a, now="2026-08-13T12:03:00Z")
    registry.release(lease_b, now="2026-08-13T12:03:00Z")

    with pytest.raises(AgentDepthError):
        registry.dispatch(_capsule(), specialist_required=True, requester_depth=1)
