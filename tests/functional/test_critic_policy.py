from __future__ import annotations

from pathlib import Path
import tomllib

import pytest

from gauntlet_guto.agents.registry import AgentRegistry, DispatchAction
from gauntlet_guto.agents.roles import AgentRole
from gauntlet_guto.critic import (
    CriticCoordinator,
    CriticFinding,
    CriticRequest,
    CriticResult,
    CriticTrigger,
    CriticVerdict,
    HardEvidenceOverrideError,
)


ROOT = Path(__file__).parents[2]


def _request(**changes: object) -> CriticRequest:
    values: dict[str, object] = {
        "run_id": "run-1",
        "session_id": "session-1",
        "scope_key": "criterion-security",
        "objective_key": "objective-v1",
        "rubric_key": "security-rubric-v1",
        "criterion_ids": ("criterion-security",),
        "evidence_refs": ("artifacts/evidence/security-v1.json",),
        "input_revision": "sha-v1",
        "triggers": (CriticTrigger.MATERIAL_RISK,),
        "finding_set": ("security-review",),
        "hard_failure_ids": (),
    }
    values.update(changes)
    return CriticRequest(**values)  # type: ignore[arg-type]


def _fix_result() -> CriticResult:
    return CriticResult(
        verdict=CriticVerdict.FIX,
        findings=(
            CriticFinding(
                id="finding-authz",
                criterion_id="criterion-security",
                summary="Authorization evidence does not cover the denied path.",
                evidence_refs=("artifacts/evidence/security-v1.json",),
            ),
        ),
    )


def test_f_cri_001_low_risk_green_skips_and_correction_resumes_original_critic() -> None:
    registry = AgentRegistry()
    coordinator = CriticCoordinator(registry)

    low_risk = coordinator.plan(_request(triggers=()))
    assert low_risk.action is DispatchAction.DIRECT
    assert low_risk.capsule is None
    assert "skip" in low_risk.reason

    initial_request = _request()
    initial = coordinator.plan(initial_request)
    assert initial.action is DispatchAction.SPAWN
    assert initial.capsule is not None
    registry.register_spawn(
        "critic-real-1", initial.capsule, now="2026-08-13T12:00:00Z"
    )
    coordinator.record_result(initial_request, _fix_result())

    corrected = coordinator.plan(
        _request(
            evidence_refs=("artifacts/evidence/security-v2.json",),
            input_revision="sha-v2",
        )
    )
    assert corrected.action is DispatchAction.RESUME
    assert corrected.agent_id == "critic-real-1"


@pytest.mark.parametrize("trigger", tuple(CriticTrigger))
def test_f_cri_001_only_enumerated_material_triggers_dispatch_critic(
    trigger: CriticTrigger,
) -> None:
    decision = CriticCoordinator(AgentRegistry()).plan(
        _request(triggers=(trigger,))
    )

    assert decision.action is DispatchAction.SPAWN
    assert decision.capsule is not None


def test_f_cri_001_identical_assessed_input_does_not_dispatch_again() -> None:
    coordinator = CriticCoordinator(AgentRegistry())
    request = _request()
    first = coordinator.plan(request)
    pending_duplicate = coordinator.plan(request)

    assert first.action is DispatchAction.SPAWN
    assert pending_duplicate.action is DispatchAction.DIRECT
    assert pending_duplicate.capsule is None
    assert "identical" in pending_duplicate.reason

    coordinator.record_result(request, _fix_result())

    duplicate = coordinator.plan(request)

    assert duplicate.action is DispatchAction.DIRECT
    assert duplicate.capsule is None
    assert "identical" in duplicate.reason


def test_q_cri_001_capsule_is_blind_small_and_rubric_bound() -> None:
    decision = CriticCoordinator(AgentRegistry()).plan(_request())
    capsule = decision.capsule

    assert capsule is not None
    assert capsule.role is AgentRole.CRITIC
    assert capsule.rubric_key == "security-rubric-v1"
    assert capsule.criterion_ids == ("criterion-security",)
    assert capsule.artifact_refs == ("artifacts/evidence/security-v1.json",)
    assert capsule.return_schema == (
        "abstain_reason",
        "evidence_refs",
        "findings",
        "verdict",
    )
    assert not hasattr(capsule, "builder_reasoning")
    assert not hasattr(capsule, "transcript")
    assert len(capsule.canonical_json().encode("utf-8")) < 4_096


def test_q_cri_001_finding_requires_criterion_and_evidence_or_abstains() -> None:
    with pytest.raises(ValueError, match="evidence_refs"):
        CriticFinding(
            id="unsupported",
            criterion_id="criterion-security",
            summary="Unsupported opinion",
            evidence_refs=(),
        )
    with pytest.raises(ValueError, match="abstain_reason"):
        CriticResult(verdict=CriticVerdict.ABSTAIN)

    abstained = CriticResult(
        verdict=CriticVerdict.ABSTAIN,
        abstain_reason="The supplied artifact does not expose the denied path.",
    )
    assert abstained.findings == ()


def test_r_cri_001_critic_cannot_override_hard_failure_or_gain_write_spawn_power() -> None:
    coordinator = CriticCoordinator(AgentRegistry())
    request = _request(
        triggers=(CriticTrigger.PERSISTENT_HARD_FAILURE,),
        hard_failure_ids=("criterion-security",),
    )
    with pytest.raises(HardEvidenceOverrideError):
        coordinator.record_result(
            request,
            CriticResult(verdict=CriticVerdict.PASS),
        )

    for filename in ("gauntlet-advisor.toml", "gauntlet-critic.toml"):
        path = ROOT / ".codex" / "agents" / filename
        payload = tomllib.loads(path.read_text(encoding="utf-8"))
        instructions = payload["developer_instructions"].lower()
        assert payload["sandbox_mode"] == "read-only"
        assert "model" not in payload
        assert "do not edit" in instructions
        assert "do not spawn" in instructions

    policy = (
        ROOT
        / "skills"
        / "gauntlet-guto"
        / "references"
        / "critic-policy.md"
    ).read_text(encoding="utf-8").lower()
    assert "pass | fix | abstain" in policy
    assert "single critic" in policy
    assert "fixed round" not in policy
    assert "simplifier" not in policy
    assert "debate" not in policy
