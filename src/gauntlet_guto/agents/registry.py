"""In-memory registry for compatible thread reuse and exact agent leases."""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Any

from .capsule import AgentCapsule
from .roles import AgentRole


class RegistryError(RuntimeError):
    pass


class AgentNotFoundError(RegistryError):
    pass


class AgentDepthError(RegistryError):
    pass


class AgentBusyError(RegistryError):
    pass


class LeaseMismatchError(RegistryError):
    pass


class AgentStatus(StrEnum):
    IDLE = "idle"
    LEASED = "leased"
    TERMINATED = "terminated"
    UNAVAILABLE = "unavailable"


class DispatchAction(StrEnum):
    DIRECT = "DIRECT"
    RESUME = "RESUME"
    SPAWN = "SPAWN"


@dataclass(frozen=True, slots=True)
class AgentLease:
    agent_id: str
    package_id: str


@dataclass(frozen=True, slots=True)
class AgentRecord:
    run_id: str
    session_id: str
    agent_id: str
    role: AgentRole
    scope_key: str
    objective_key: str
    rubric_key: str
    finding_set: tuple[str, ...]
    ownership: tuple[str, ...]
    criterion_ids: tuple[str, ...]
    artifact_refs: tuple[str, ...]
    return_schema: tuple[str, ...]
    status: AgentStatus
    lease_package_id: str | None
    created_at: str
    updated_at: str

    @classmethod
    def from_capsule(
        cls, agent_id: str, capsule: AgentCapsule, *, now: str
    ) -> AgentRecord:
        return cls(
            run_id=capsule.run_id,
            session_id=capsule.session_id,
            agent_id=agent_id,
            role=capsule.role,
            scope_key=capsule.scope_key,
            objective_key=capsule.objective_key,
            rubric_key=capsule.rubric_key,
            finding_set=capsule.finding_set,
            ownership=capsule.ownership,
            criterion_ids=capsule.criterion_ids,
            artifact_refs=capsule.artifact_refs,
            return_schema=capsule.return_schema,
            status=AgentStatus.IDLE,
            lease_package_id=None,
            created_at=now,
            updated_at=now,
        )

    def is_compatible(self, capsule: AgentCapsule) -> bool:
        return (
            self.status is AgentStatus.IDLE
            and self.run_id == capsule.run_id
            and self.session_id == capsule.session_id
            and self.role is capsule.role
            and self.scope_key == capsule.scope_key
            and self.objective_key == capsule.objective_key
            and self.rubric_key == capsule.rubric_key
            and self.finding_set == capsule.finding_set
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "agent_id": self.agent_id,
            "role": self.role.value,
            "scope_key": self.scope_key,
            "objective_key": self.objective_key,
            "rubric_key": self.rubric_key,
            "finding_set": list(self.finding_set),
            "ownership": list(self.ownership),
            "criterion_ids": list(self.criterion_ids),
            "artifact_refs": list(self.artifact_refs),
            "return_schema": list(self.return_schema),
            "status": self.status.value,
            "lease_package_id": self.lease_package_id,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True, slots=True)
class DispatchDecision:
    action: DispatchAction
    agent_id: str | None
    capsule: AgentCapsule
    reason: str


class AgentRegistry:
    """Tracks runtime-returned agent IDs; it never invents a resumable ID."""

    def __init__(self) -> None:
        self._records: dict[str, AgentRecord] = {}
        self._spawn_count = 0

    @property
    def spawn_count(self) -> int:
        return self._spawn_count

    @property
    def records(self) -> tuple[AgentRecord, ...]:
        return tuple(self._records[key] for key in sorted(self._records))

    def get(self, agent_id: str) -> AgentRecord:
        try:
            return self._records[agent_id]
        except KeyError as exc:
            raise AgentNotFoundError(f"unknown agent_id: {agent_id}") from exc

    def dispatch(
        self,
        capsule: AgentCapsule,
        *,
        specialist_required: bool,
        requester_depth: int = 0,
    ) -> DispatchDecision:
        if requester_depth < 0:
            raise AgentDepthError("requester_depth must not be negative")
        if not specialist_required:
            return DispatchDecision(
                DispatchAction.DIRECT,
                None,
                capsule,
                "specialist adds no required information or ownership",
            )
        if requester_depth >= 1:
            raise AgentDepthError("depth greater than one is forbidden; child cannot dispatch child")

        compatible = [
            record for record in self._records.values() if record.is_compatible(capsule)
        ]
        if compatible:
            selected = max(compatible, key=lambda item: (item.updated_at, item.agent_id))
            return DispatchDecision(
                DispatchAction.RESUME,
                selected.agent_id,
                capsule,
                "same run/session/role/scope/objective/rubric/finding-set is live",
            )
        return DispatchDecision(
            DispatchAction.SPAWN,
            None,
            capsule,
            "no compatible live agent; start fresh with the bounded capsule",
        )

    def register_spawn(
        self, agent_id: str, capsule: AgentCapsule, *, now: str
    ) -> AgentRecord:
        if not isinstance(agent_id, str) or not agent_id.strip():
            raise RegistryError("runtime agent_id must not be empty")
        if not isinstance(now, str) or not now.strip():
            raise RegistryError("now must not be empty")
        if agent_id in self._records:
            raise RegistryError(f"agent_id already registered: {agent_id}")
        record = AgentRecord.from_capsule(agent_id, capsule, now=now)
        self._records[agent_id] = record
        self._spawn_count += 1
        return record

    def lease(self, agent_id: str, *, package_id: str, now: str) -> AgentLease:
        record = self.get(agent_id)
        if record.status is not AgentStatus.IDLE:
            raise AgentBusyError(f"agent {agent_id} is not idle: {record.status.value}")
        if not package_id.strip():
            raise RegistryError("package_id must not be empty")
        self._records[agent_id] = replace(
            record,
            status=AgentStatus.LEASED,
            lease_package_id=package_id,
            updated_at=now,
        )
        return AgentLease(agent_id, package_id)

    def release(self, lease: AgentLease, *, now: str) -> AgentRecord:
        record = self.get(lease.agent_id)
        if (
            record.status is not AgentStatus.LEASED
            or record.lease_package_id != lease.package_id
        ):
            raise LeaseMismatchError(
                f"lease does not match agent {lease.agent_id} and package {lease.package_id}"
            )
        released = replace(
            record,
            status=AgentStatus.IDLE,
            lease_package_id=None,
            updated_at=now,
        )
        self._records[lease.agent_id] = released
        return released

    def terminate(self, agent_id: str, *, now: str) -> AgentRecord:
        record = self.get(agent_id)
        terminated = replace(
            record,
            status=AgentStatus.TERMINATED,
            lease_package_id=None,
            updated_at=now,
        )
        self._records[agent_id] = terminated
        return terminated

    def mark_unavailable(self, agent_id: str, *, now: str) -> AgentRecord:
        record = self.get(agent_id)
        unavailable = replace(
            record,
            status=AgentStatus.UNAVAILABLE,
            lease_package_id=None,
            updated_at=now,
        )
        self._records[agent_id] = unavailable
        return unavailable


__all__ = [
    "AgentBusyError",
    "AgentDepthError",
    "AgentLease",
    "AgentNotFoundError",
    "AgentRecord",
    "AgentRegistry",
    "AgentStatus",
    "DispatchAction",
    "DispatchDecision",
    "LeaseMismatchError",
    "RegistryError",
]
