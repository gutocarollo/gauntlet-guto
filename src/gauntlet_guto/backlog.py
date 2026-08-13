"""Explicit pending work; drift is never silently discarded."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Priority(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    BLOCKING = "BLOCKING"


@dataclass(frozen=True, slots=True)
class BacklogItem:
    id: str
    summary: str
    evidence_ref: str
    reason: str
    priority: Priority
    resume_condition: str
    drift: bool = False

    def __post_init__(self) -> None:
        for name in ("id", "summary", "evidence_ref", "reason", "resume_condition"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be empty")
