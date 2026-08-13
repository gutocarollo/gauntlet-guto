"""Append-only event values and precise rejection errors."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import json
from typing import Any

from .contracts import ContractError, canonical_json, validate_identifier


class EventLogError(ValueError):
    """Base class for an invalid event append or corrupted event log."""


class EventIdentityError(EventLogError):
    """Base class for an event bound to the wrong run identity."""


class CrossRunEventError(EventIdentityError):
    """Raised when an event targets a different run."""


class CrossSessionEventError(EventIdentityError):
    """Raised when an event targets a different session."""


class EventSequenceError(EventLogError):
    """Base class for non-contiguous event sequence numbers."""


class EventCollisionError(EventSequenceError):
    """Raised when an event sequence number was already used."""


class EventGapError(EventSequenceError):
    """Raised when an event skips the next required sequence number."""


def _copy_payload(value: Mapping[str, Any]) -> dict[str, Any]:
    try:
        copied = json.loads(canonical_json(value))
    except (TypeError, ValueError) as exc:
        raise ContractError(f"event payload must be canonical JSON: {exc}") from exc
    if not isinstance(copied, dict):
        raise ContractError("event payload must be a JSON object")
    return copied


@dataclass(frozen=True, slots=True)
class Event:
    run_id: str
    session_id: str
    seq: int
    kind: str
    occurred_at: str
    payload: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        validate_identifier(self.run_id, field_name="event.run_id")
        validate_identifier(self.session_id, field_name="event.session_id")
        if isinstance(self.seq, bool) or not isinstance(self.seq, int) or self.seq < 1:
            raise ContractError("event.seq must be a positive integer")
        if not isinstance(self.kind, str) or not self.kind.strip():
            raise ContractError("event.kind must be a non-empty string")
        if not isinstance(self.occurred_at, str) or not self.occurred_at.strip():
            raise ContractError("event.occurred_at must be a non-empty string")
        if not isinstance(self.payload, Mapping):
            raise ContractError("event.payload must be a mapping")
        object.__setattr__(self, "payload", _copy_payload(self.payload))

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "seq": self.seq,
            "kind": self.kind,
            "occurred_at": self.occurred_at,
            "payload": dict(self.payload),
        }

    def canonical_json(self) -> str:
        return canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> Event:
        return cls(
            run_id=value["run_id"],
            session_id=value["session_id"],
            seq=value["seq"],
            kind=value["kind"],
            occurred_at=value["occurred_at"],
            payload=value.get("payload", {}),
        )

    @classmethod
    def from_json(cls, value: str | bytes) -> Event:
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ContractError("event JSON must contain an object")
        return cls.from_dict(parsed)

