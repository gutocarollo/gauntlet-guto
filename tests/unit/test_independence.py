from __future__ import annotations

from gauntlet_guto.agents.roles import AgentRole
from gauntlet_guto.independence import (
    IndependenceClaim,
    build_spawn_capsule,
    pairwise_independence,
    select_fanout,
)
from gauntlet_guto.packages import WorkPackage
from gauntlet_guto.scheduler import Action, choose_next


def _package(package_id: str, **changes: object) -> WorkPackage:
    values: dict[str, object] = {
        "id": package_id,
        "goal": f"implement {package_id}",
        "acceptance_ids": (f"criterion-{package_id}",),
        "owned_resources": (f"src/{package_id}/**",),
        "estimated_seconds": 60,
    }
    values.update(changes)
    return WorkPackage(**values)  # type: ignore[arg-type]


def _claim(package_id: str, **changes: object) -> IndependenceClaim:
    values: dict[str, object] = {
        "package_id": package_id,
        "write_paths": (f"src/{package_id}/**",),
        "exclusive_resources": (f"lock:{package_id}",),
        "state_keys": (f"state:{package_id}",),
        "decision_keys": (f"decision:{package_id}",),
        "artifact_refs": (f"artifacts/context/{package_id}.json",),
        "return_schema": ("summary", "artifact_refs", "gaps", "next_action"),
        "expected_wall_time_savings_seconds": 30,
    }
    values.update(changes)
    return IndependenceClaim(**values)  # type: ignore[arg-type]


def test_f_par_001_disjoint_packages_use_only_available_safe_slots() -> None:
    packages = [_package("api"), _package("docs"), _package("tests")]
    claims = {package.id: _claim(package.id) for package in packages}

    decision = choose_next(
        packages,
        remaining_seconds=300,
        available_slots=2,
        fanout_claims=claims,
    )

    assert decision.action is Action.SPAWN
    assert decision.package_ids == ("api", "docs")
    assert len(decision.package_ids) == 2
    assert decision.join_required is True
    assert "pairwise independent" in decision.reason


def test_f_par_001_overlap_or_dependency_forces_sequential_execution() -> None:
    api = _package("api", owned_resources=("src/shared/**",))
    docs = _package("docs", owned_resources=("src/shared/readme.md",))
    overlap_claims = {
        "api": _claim("api", write_paths=("src/shared/**",)),
        "docs": _claim("docs", write_paths=("src/shared/readme.md",)),
    }

    overlap = pairwise_independence(
        api, overlap_claims["api"], docs, overlap_claims["docs"]
    )
    decision = choose_next(
        [api, docs],
        remaining_seconds=300,
        available_slots=4,
        fanout_claims=overlap_claims,
    )

    assert overlap.safe is False
    assert "ownership/write overlap" in overlap.reasons
    assert decision.action is Action.DIRECT
    assert decision.join_required is False
    assert len(decision.package_ids) == 1

    dependent = _package("dependent", dependencies=("api",))
    dependency = pairwise_independence(
        _package("api"), _claim("api"), dependent, _claim("dependent")
    )
    assert dependency.safe is False
    assert "dependency coupling" in dependency.reasons


def test_f_par_001_budget_filters_lanes_without_filling_slots() -> None:
    packages = [
        _package("short", estimated_seconds=30),
        _package("also-short", estimated_seconds=40),
        _package("too-long", estimated_seconds=301),
        _package("no-gain", estimated_seconds=20),
    ]
    claims = {package.id: _claim(package.id) for package in packages}
    claims["no-gain"] = _claim(
        "no-gain", expected_wall_time_savings_seconds=0
    )

    plan = select_fanout(
        packages,
        claims,
        available_slots=10,
        remaining_seconds=300,
    )

    assert plan.package_ids == ("short", "also-short")
    assert plan.lane_count == 2


def test_f_par_001_selector_maximizes_safe_lanes_instead_of_greedy_priority() -> None:
    blocker = _package(
        "blocker", owned_resources=("src/shared/**",), estimated_seconds=10
    )
    lane_b = _package(
        "lane-b", owned_resources=("src/shared/b/**",), estimated_seconds=20
    )
    lane_c = _package(
        "lane-c", owned_resources=("src/shared/c/**",), estimated_seconds=30
    )
    claims = {
        "blocker": _claim("blocker", write_paths=("src/shared/**",)),
        "lane-b": _claim("lane-b", write_paths=("src/shared/b/**",)),
        "lane-c": _claim("lane-c", write_paths=("src/shared/c/**",)),
    }

    plan = select_fanout(
        [blocker, lane_b, lane_c],
        claims,
        available_slots=2,
        remaining_seconds=300,
    )

    assert plan.package_ids == ("lane-b", "lane-c")


def test_q_par_001_spawn_capsule_has_small_explicit_ownership_and_return_contract() -> None:
    package = _package(
        "api",
        acceptance_ids=("criterion-api", "criterion-regression"),
        owned_resources=("src/api/**",),
    )
    claim = _claim(
        "api",
        write_paths=("tests/api/**",),
        artifact_refs=("artifacts/context/api.json", "tasks/plan.md"),
    )

    capsule = build_spawn_capsule(
        package,
        claim,
        run_id="run-1",
        session_id="session-1",
        role=AgentRole.BUILDER,
        objective_key="objective-v1",
        rubric_key="rubric-v1",
    )

    assert capsule.ownership == ("src/api/**", "tests/api/**")
    assert capsule.criterion_ids == ("criterion-api", "criterion-regression")
    assert capsule.artifact_refs == ("artifacts/context/api.json", "tasks/plan.md")
    assert capsule.return_schema == ("artifact_refs", "gaps", "next_action", "summary")
    assert len(capsule.canonical_json().encode("utf-8")) < 4_096
