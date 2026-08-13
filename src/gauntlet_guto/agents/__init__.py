"""Provider-local specialist contracts with bounded context and exact leases."""

from .capsule import AgentCapsule
from .registry import AgentRegistry, DispatchAction
from .roles import AgentRole

__all__ = ["AgentCapsule", "AgentRegistry", "AgentRole", "DispatchAction"]
