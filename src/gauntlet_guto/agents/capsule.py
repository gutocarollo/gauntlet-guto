"""Bounded context passed to a specialist instead of a transcript dump."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from .roles import AgentRole


MAX_CAPSULE_BYTES = 16_384
MAX_ITEMS_PER_FIELD = 64
MAX_VALUE_CHARS = 1_024


def _text(value: str, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must not be empty")
    if len(value) > MAX_VALUE_CHARS:
        raise ValueError(f"{field_name} exceeds {MAX_VALUE_CHARS} characters")
    return value


def _items(values: tuple[str, ...], *, field_name: str) -> tuple[str, ...]:
    values = tuple(values)
    if len(values) > MAX_ITEMS_PER_FIELD:
        raise ValueError(f"{field_name} exceeds {MAX_ITEMS_PER_FIELD} items")
    return tuple(
        sorted({_text(value, field_name=f"{field_name}[]") for value in values})
    )


@dataclass(frozen=True, slots=True)
class AgentCapsule:
    run_id: str
    session_id: str
    role: AgentRole
    scope_key: str
    objective_key: str
    rubric_key: str
    finding_set: tuple[str, ...]
    ownership: tuple[str, ...]
    criterion_ids: tuple[str, ...]
    artifact_refs: tuple[str, ...]
    return_schema: tuple[str, ...]

    def __post_init__(self) -> None:
        for field_name in (
            "run_id",
            "session_id",
            "scope_key",
            "objective_key",
            "rubric_key",
        ):
            _text(getattr(self, field_name), field_name=field_name)
        if not isinstance(self.role, AgentRole):
            object.__setattr__(self, "role", AgentRole(self.role))
        for field_name in (
            "finding_set",
            "ownership",
            "criterion_ids",
            "artifact_refs",
            "return_schema",
        ):
            object.__setattr__(
                self,
                field_name,
                _items(getattr(self, field_name), field_name=field_name),
            )
        if not self.criterion_ids:
            raise ValueError("criterion_ids must not be empty")
        if not self.return_schema:
            raise ValueError("return_schema must not be empty")
        if len(self.canonical_json().encode("utf-8")) > MAX_CAPSULE_BYTES:
            raise ValueError(f"agent capsule exceeds {MAX_CAPSULE_BYTES} bytes")

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "role": self.role.value,
            "scope_key": self.scope_key,
            "objective_key": self.objective_key,
            "rubric_key": self.rubric_key,
            "finding_set": list(self.finding_set),
            "ownership": list(self.ownership),
            "criterion_ids": list(self.criterion_ids),
            "artifact_refs": list(self.artifact_refs),
            "return_schema": list(self.return_schema),
        }

    def canonical_json(self) -> str:
        return json.dumps(
            self.to_dict(),
            ensure_ascii=False,
            separators=(",", ":"),
            sort_keys=True,
        )


__all__ = ["AgentCapsule", "MAX_CAPSULE_BYTES"]
