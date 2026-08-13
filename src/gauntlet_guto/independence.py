"""Pairwise independence proof and bounded fan-out selection."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .agents.capsule import AgentCapsule
from .agents.roles import AgentRole
from .packages import PackageStatus, WorkPackage


def _normalized(values: Iterable[str], *, field_name: str) -> tuple[str, ...]:
    result: set[str] = set()
    for value in values:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} must contain non-empty strings")
        result.add(value.strip())
    return tuple(sorted(result))


@dataclass(frozen=True, slots=True)
class IndependenceClaim:
    package_id: str
    write_paths: tuple[str, ...]
    exclusive_resources: tuple[str, ...]
    state_keys: tuple[str, ...]
    decision_keys: tuple[str, ...]
    artifact_refs: tuple[str, ...]
    return_schema: tuple[str, ...]
    expected_wall_time_savings_seconds: int
    read_only: bool = False

    def __post_init__(self) -> None:
        if not self.package_id.strip():
            raise ValueError("package_id must not be empty")
        for field_name in (
            "write_paths",
            "exclusive_resources",
            "state_keys",
            "decision_keys",
            "artifact_refs",
            "return_schema",
        ):
            object.__setattr__(
                self,
                field_name,
                _normalized(getattr(self, field_name), field_name=field_name),
            )
        if self.expected_wall_time_savings_seconds < 0:
            raise ValueError("expected_wall_time_savings_seconds must not be negative")


@dataclass(frozen=True, slots=True)
class IndependenceCheck:
    safe: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class FanoutPlan:
    package_ids: tuple[str, ...]
    reason: str

    @property
    def lane_count(self) -> int:
        return len(self.package_ids)


def _path_root(value: str) -> str:
    for suffix in ("/**", "/*"):
        if value.endswith(suffix):
            return value[: -len(suffix)].rstrip("/")
    return value.rstrip("/")


def _resource_overlaps(left: str, right: str) -> bool:
    left_root = _path_root(left)
    right_root = _path_root(right)
    if left_root == right_root:
        return True
    if ":" in left_root or ":" in right_root:
        return False
    return left_root.startswith(f"{right_root}/") or right_root.startswith(
        f"{left_root}/"
    )


def _sets_overlap(left: Iterable[str], right: Iterable[str]) -> bool:
    return any(
        _resource_overlaps(left_item, right_item)
        for left_item in left
        for right_item in right
    )


def _validate_binding(package: WorkPackage, claim: IndependenceClaim) -> None:
    if package.id != claim.package_id:
        raise ValueError(
            f"claim {claim.package_id!r} does not belong to package {package.id!r}"
        )


def pairwise_independence(
    left: WorkPackage,
    left_claim: IndependenceClaim,
    right: WorkPackage,
    right_claim: IndependenceClaim,
) -> IndependenceCheck:
    _validate_binding(left, left_claim)
    _validate_binding(right, right_claim)
    reasons: list[str] = []
    if left.id in right.dependencies or right.id in left.dependencies:
        reasons.append("dependency coupling")

    left_writes = (*left.owned_resources, *left_claim.write_paths)
    right_writes = (*right.owned_resources, *right_claim.write_paths)
    if _sets_overlap(left_writes, right_writes):
        reasons.append("ownership/write overlap")
    if _sets_overlap(
        left_claim.exclusive_resources, right_claim.exclusive_resources
    ):
        reasons.append("exclusive resource overlap")
    if set(left_claim.state_keys) & set(right_claim.state_keys):
        reasons.append("state coupling")
    if set(left_claim.decision_keys) & set(right_claim.decision_keys):
        reasons.append("decision coupling")
    return IndependenceCheck(not reasons, tuple(reasons))


def _eligible(
    package: WorkPackage,
    claim: IndependenceClaim,
    *,
    remaining_seconds: int,
) -> bool:
    _validate_binding(package, claim)
    has_ownership = bool(package.owned_resources or claim.write_paths)
    return (
        package.status is PackageStatus.READY
        and package.estimated_seconds <= remaining_seconds
        and claim.expected_wall_time_savings_seconds > 0
        and bool(claim.artifact_refs)
        and bool(claim.return_schema)
        and (claim.read_only or has_ownership)
    )


def select_fanout(
    packages: Iterable[WorkPackage],
    claims: Mapping[str, IndependenceClaim],
    *,
    available_slots: int,
    remaining_seconds: int,
) -> FanoutPlan:
    """Greedily select a deterministic pairwise-safe lane set.

    Missing claims, zero expected gain, and packages that cannot finish within
    the remaining wall-time budget are not fan-out candidates.
    """

    if available_slots < 1 or remaining_seconds <= 0:
        return FanoutPlan((), "no slot or time budget available")
    ordered = sorted(
        (
            package
            for package in packages
            if package.id in claims
            and _eligible(
                package, claims[package.id], remaining_seconds=remaining_seconds
            )
        ),
        key=lambda item: (0 if item.hard_gap else 1, item.estimated_seconds, item.id),
    )
    lane_limit = min(available_slots, len(ordered))
    compatibility: dict[tuple[str, str], bool] = {}
    for index, package in enumerate(ordered):
        for other in ordered[index + 1 :]:
            safe = pairwise_independence(
                package,
                claims[package.id],
                other,
                claims[other.id],
            ).safe
            compatibility[(package.id, other.id)] = safe
            compatibility[(other.id, package.id)] = safe

    best: list[WorkPackage] = []

    def expand(candidates: list[WorkPackage], selected: list[WorkPackage]) -> bool:
        nonlocal best
        if len(selected) > len(best):
            best = list(selected)
        if len(best) == lane_limit:
            return True
        while candidates:
            if len(selected) + len(candidates) <= len(best):
                return False
            candidate = candidates[0]
            tail = candidates[1:]
            compatible_tail = [
                other
                for other in tail
                if compatibility[(candidate.id, other.id)]
            ]
            if expand(compatible_tail, [*selected, candidate]):
                return True
            candidates = tail
        return False

    expand(list(ordered), [])
    selected = best
    package_ids = tuple(package.id for package in selected)
    reason = (
        f"{len(package_ids)} pairwise independent package(s) fit "
        f"{available_slots} slot(s) and {remaining_seconds}s budget"
    )
    return FanoutPlan(package_ids, reason)


def build_spawn_capsule(
    package: WorkPackage,
    claim: IndependenceClaim,
    *,
    run_id: str,
    session_id: str,
    role: AgentRole,
    objective_key: str,
    rubric_key: str,
) -> AgentCapsule:
    _validate_binding(package, claim)
    if not claim.return_schema:
        raise ValueError("fan-out claim needs an explicit return_schema")
    if not claim.artifact_refs:
        raise ValueError("fan-out claim needs bounded artifact_refs")
    return AgentCapsule(
        run_id=run_id,
        session_id=session_id,
        role=role,
        scope_key=package.id,
        objective_key=objective_key,
        rubric_key=rubric_key,
        finding_set=(),
        ownership=tuple(sorted(set(package.owned_resources + claim.write_paths))),
        criterion_ids=package.acceptance_ids,
        artifact_refs=claim.artifact_refs,
        return_schema=claim.return_schema,
    )


__all__ = [
    "FanoutPlan",
    "IndependenceCheck",
    "IndependenceClaim",
    "build_spawn_capsule",
    "pairwise_independence",
    "select_fanout",
]
