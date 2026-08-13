"""Small fixed role vocabulary; roles describe permissions, not model choices."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AgentRole(StrEnum):
    SCOUT = "scout"
    BUILDER = "builder"
    ADVISOR = "advisor"
    CRITIC = "critic"


@dataclass(frozen=True, slots=True)
class RolePolicy:
    read_only: bool
    may_spawn: bool
    purpose: str


ROLE_POLICIES = {
    AgentRole.SCOUT: RolePolicy(True, False, "collect bounded source evidence"),
    AgentRole.BUILDER: RolePolicy(False, False, "own and implement one disjoint package"),
    AgentRole.ADVISOR: RolePolicy(True, False, "advise without owning execution"),
    AgentRole.CRITIC: RolePolicy(True, False, "blindly assess eligible evidence"),
}


def policy_for(role: AgentRole) -> RolePolicy:
    return ROLE_POLICIES[AgentRole(role)]


__all__ = ["AgentRole", "ROLE_POLICIES", "RolePolicy", "policy_for"]
