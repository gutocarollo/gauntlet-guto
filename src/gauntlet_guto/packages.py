"""Small, serializable work packages used by the root scheduler."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class PackageStatus(StrEnum):
    PENDING = "PENDING"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"


class Risk(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True, slots=True)
class WorkPackage:
    id: str
    goal: str
    acceptance_ids: tuple[str, ...]
    status: PackageStatus = PackageStatus.READY
    dependencies: tuple[str, ...] = ()
    owned_resources: tuple[str, ...] = ()
    risk: Risk = Risk.LOW
    estimated_seconds: int = 60
    hard_gap: bool = False
    probe: str | None = None
    metadata: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("package id must not be empty")
        if not self.goal.strip():
            raise ValueError(f"package {self.id!r} goal must not be empty")
        if not self.acceptance_ids:
            raise ValueError(f"package {self.id!r} needs at least one acceptance id")
        if self.estimated_seconds <= 0:
            raise ValueError("estimated_seconds must be positive")
