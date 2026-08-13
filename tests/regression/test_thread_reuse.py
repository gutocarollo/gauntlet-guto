from __future__ import annotations

from gauntlet_guto.agents.capsule import AgentCapsule
from gauntlet_guto.agents.registry import AgentRegistry, DispatchAction
from gauntlet_guto.agents.roles import AgentRole


def _critic_capsule(*, finding_set: tuple[str, ...] = ("finding-1",)) -> AgentCapsule:
    return AgentCapsule(
        run_id="run-1",
        session_id="session-1",
        role=AgentRole.CRITIC,
        scope_key="criterion-security",
        objective_key="objective-v1",
        rubric_key="security-rubric-v1",
        finding_set=finding_set,
        ownership=(),
        criterion_ids=("criterion-security",),
        artifact_refs=("artifacts/evidence/security.json",),
        return_schema=("verdict", "findings", "evidence_refs"),
    )


def test_f_agt_001_dead_thread_is_not_reused_and_gets_a_bounded_capsule() -> None:
    registry = AgentRegistry()
    capsule = _critic_capsule()
    registry.register_spawn("critic-dead", capsule, now="2026-08-13T12:00:00Z")
    registry.mark_unavailable("critic-dead", now="2026-08-13T12:01:00Z")

    decision = registry.dispatch(capsule, specialist_required=True)

    assert decision.action is DispatchAction.SPAWN
    assert decision.agent_id is None
    assert decision.capsule == capsule
    assert decision.capsule.artifact_refs == ("artifacts/evidence/security.json",)
    assert not hasattr(decision.capsule, "transcript")


def test_f_agt_001_changed_finding_set_opens_fresh_thread() -> None:
    registry = AgentRegistry()
    original = _critic_capsule()
    registry.register_spawn("critic-live", original, now="2026-08-13T12:00:00Z")

    same = registry.dispatch(original, specialist_required=True)
    changed = registry.dispatch(
        _critic_capsule(finding_set=("finding-2",)), specialist_required=True
    )

    assert same.action is DispatchAction.RESUME
    assert same.agent_id == "critic-live"
    assert changed.action is DispatchAction.SPAWN
    assert changed.agent_id is None
