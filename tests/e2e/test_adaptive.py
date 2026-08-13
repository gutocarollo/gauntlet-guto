from __future__ import annotations

import pytest

from gauntlet_guto.agents.registry import AgentRegistry, DispatchAction
from gauntlet_guto.agents.roles import AgentRole
from gauntlet_guto.critic import (
    CriticCoordinator,
    CriticRequest,
    CriticResult,
    CriticTrigger,
    CriticVerdict,
    HardEvidenceOverrideError,
)
from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
)
from gauntlet_guto.independence import (
    IndependenceClaim,
    build_spawn_capsule,
)
from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.scheduler import Action, choose_next


def _package(package_id: str, path: str) -> WorkPackage:
    return WorkPackage(
        id=package_id,
        goal=f"produce evidence for {package_id}",
        acceptance_ids=(f"criterion-{package_id}",),
        owned_resources=(path,),
        estimated_seconds=60,
    )


def _claim(package_id: str, path: str) -> IndependenceClaim:
    return IndependenceClaim(
        package_id=package_id,
        write_paths=(path,),
        exclusive_resources=(f"lock:{package_id}",),
        state_keys=(f"state:{package_id}",),
        decision_keys=(f"decision:{package_id}",),
        artifact_refs=(f"artifacts/context/{package_id}.json",),
        return_schema=("summary", "artifact_refs", "gaps", "next_action"),
        expected_wall_time_savings_seconds=30,
    )


def _critic_request(**changes: object) -> CriticRequest:
    values: dict[str, object] = {
        "run_id": "adaptive-run",
        "session_id": "adaptive-session",
        "scope_key": "release-evidence",
        "objective_key": "objective-v1",
        "rubric_key": "release-rubric-v1",
        "criterion_ids": ("criterion-release",),
        "evidence_refs": ("artifacts/evidence/release.json",),
        "input_revision": "candidate-v1",
        "triggers": (CriticTrigger.MATERIAL_RISK,),
        "finding_set": ("release-readiness",),
        "hard_failure_ids": (),
    }
    values.update(changes)
    return CriticRequest(**values)  # type: ignore[arg-type]


def test_f_e2e_003_adaptive_fanout_reuses_real_ids_and_critic_is_conditional() -> None:
    api = _package("api", "src/api/**")
    docs = _package("docs", "docs/**")
    claims = {
        "api": _claim("api", "src/api/**"),
        "docs": _claim("docs", "docs/**"),
    }

    fanout = choose_next(
        (api, docs),
        remaining_seconds=600,
        available_slots=4,
        fanout_claims=claims,
    )

    assert fanout.action is Action.SPAWN
    assert fanout.package_ids == ("api", "docs")
    assert fanout.join_required is True

    registry = AgentRegistry()
    runtime_ids = {
        "api": "runtime-thread-api-901",
        "docs": "runtime-thread-docs-902",
    }
    capsules = {}
    for package in (api, docs):
        capsule = build_spawn_capsule(
            package,
            claims[package.id],
            run_id="adaptive-run",
            session_id="adaptive-session",
            role=AgentRole.BUILDER,
            objective_key="objective-v1",
            rubric_key="implementation-rubric-v1",
        )
        capsules[package.id] = capsule
        initial = registry.dispatch(capsule, specialist_required=True)
        assert initial.action is DispatchAction.SPAWN
        # Only an ID actually returned by the runtime becomes resumable.
        registry.register_spawn(
            runtime_ids[package.id],
            capsule,
            now="2026-08-13T21:00:00Z",
        )
        lease = registry.lease(
            runtime_ids[package.id],
            package_id=package.id,
            now="2026-08-13T21:00:01Z",
        )
        registry.release(lease, now="2026-08-13T21:01:00Z")

    resumed = {
        package_id: registry.dispatch(capsule, specialist_required=True)
        for package_id, capsule in capsules.items()
    }
    assert {key: value.action for key, value in resumed.items()} == {
        "api": DispatchAction.RESUME,
        "docs": DispatchAction.RESUME,
    }
    assert {key: value.agent_id for key, value in resumed.items()} == runtime_ids
    assert registry.spawn_count == 2

    shared_a = _package("shared-a", "src/shared/**")
    shared_b = _package("shared-b", "src/shared/config.py")
    coupled = choose_next(
        (shared_a, shared_b),
        remaining_seconds=600,
        available_slots=4,
        fanout_claims={
            "shared-a": _claim("shared-a", "src/shared/**"),
            "shared-b": _claim("shared-b", "src/shared/config.py"),
        },
    )
    assert coupled.action is Action.DIRECT
    assert len(coupled.package_ids) == 1
    assert coupled.join_required is False

    critic_registry = AgentRegistry()
    critics = CriticCoordinator(critic_registry)
    low_risk = critics.plan(_critic_request(triggers=()))
    assert low_risk.action is DispatchAction.DIRECT
    assert low_risk.capsule is None

    review = _critic_request()
    first = critics.plan(review)
    assert first.action is DispatchAction.SPAWN
    assert first.capsule is not None
    critic_registry.register_spawn(
        "runtime-thread-critic-903",
        first.capsule,
        now="2026-08-13T21:02:00Z",
    )
    assert critics.plan(review).action is DispatchAction.DIRECT
    critics.record_result(review, CriticResult(CriticVerdict.PASS))
    assert critics.plan(review).action is DispatchAction.DIRECT

    corrected = critics.plan(_critic_request(input_revision="candidate-v2"))
    assert corrected.action is DispatchAction.RESUME
    assert corrected.agent_id == "runtime-thread-critic-903"

    manifest = EvidenceManifest("candidate-hard-failure")
    manifest.add(
        EvidenceRecord(
            criterion_id="criterion-release",
            producer=Producer.COMMAND,
            invocation="pytest -q tests/e2e",
            status=EvidenceStatus.FAIL,
            artifact_ref="artifacts/evidence/e2e.xml",
            observed_at="2026-08-13T21:03:00Z",
            input_revision="candidate-hard-failure",
        )
    )
    manifest.add(
        EvidenceRecord(
            criterion_id="criterion-release",
            producer=Producer.CRITIC,
            invocation="blind critic",
            status=EvidenceStatus.PASS,
            artifact_ref="artifacts/evidence/critic.json",
            observed_at="2026-08-13T21:03:01Z",
            input_revision="candidate-hard-failure",
            hard=False,
        )
    )
    assert manifest.status_for("criterion-release") is EvidenceStatus.FAIL

    hard_failure = _critic_request(
        input_revision="candidate-hard-failure",
        triggers=(CriticTrigger.PERSISTENT_HARD_FAILURE,),
        hard_failure_ids=("criterion-release",),
    )
    with pytest.raises(HardEvidenceOverrideError):
        critics.record_result(hard_failure, CriticResult(CriticVerdict.PASS))

