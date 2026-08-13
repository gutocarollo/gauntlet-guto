"""Provider-neutral values for optional, non-authoritative memory."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import hashlib
import re
from typing import Any

from gauntlet_guto.contracts import canonical_json, validate_identifier


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class RecallStatus(StrEnum):
    AVAILABLE = "AVAILABLE"
    EMPTY = "EMPTY"
    DISABLED = "DISABLED"
    TIMED_OUT = "TIMED_OUT"
    CIRCUIT_OPEN = "CIRCUIT_OPEN"
    FAILED = "FAILED"


class MemoryEventKind(StrEnum):
    PLAN_APPROVED = "plan_approved"
    CHECKPOINT_ACCEPTED = "checkpoint_accepted"
    ATTEMPT_LEARNING = "attempt_learning"
    CORRECTION = "correction"
    RUN_SUMMARY = "run_summary"


def _required_text(value: str, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a non-empty string")
    return value


def _optional_text(value: str | None, name: str) -> str | None:
    if value is None:
        return None
    return _required_text(value, name)


def _sha(value: str, name: str) -> str:
    if not isinstance(value, str) or not _SHA256.fullmatch(value):
        raise ValueError(f"{name} must be a lowercase SHA-256 hex digest")
    return value


def _refs(values: tuple[str, ...], name: str) -> tuple[str, ...]:
    refs = tuple(values)
    if not refs or any(not isinstance(value, str) or not value.strip() for value in refs):
        raise ValueError(f"{name} must contain non-empty references")
    return tuple(sorted(set(refs)))


def _repository_identity(value: str) -> str:
    _required_text(value, "memory.repository_identity")
    if len(value) > 512 or any(ord(character) < 32 for character in value):
        raise ValueError("memory.repository_identity contains unsafe characters")
    return value


@dataclass(frozen=True, slots=True)
class MemoryQuery:
    repository_identity: str
    run_id: str
    criterion_id: str
    text: str
    max_tokens: int = 800

    def __post_init__(self) -> None:
        _repository_identity(self.repository_identity)
        validate_identifier(self.run_id, field_name="memory.run_id")
        validate_identifier(self.criterion_id, field_name="memory.criterion_id")
        _required_text(self.text, "memory.query.text")
        if isinstance(self.max_tokens, bool) or not isinstance(self.max_tokens, int):
            raise ValueError("memory.query.max_tokens must be an integer")
        if not 1 <= self.max_tokens <= 1_000:
            raise ValueError("memory.query.max_tokens must be between 1 and 1000")

    @property
    def tags(self) -> tuple[str, str]:
        return (
            f"repo:{self.repository_identity}",
            f"criterion:{self.criterion_id}",
        )


@dataclass(frozen=True, slots=True)
class MemoryHint:
    text: str
    memory_id: str
    source_sha: str
    evidence_refs: tuple[str, ...]
    occurred_at: str | None = None
    retrieved_at: str | None = None
    untrusted: bool = field(default=True, init=False)
    stale_possible: bool = field(default=True, init=False)

    def __post_init__(self) -> None:
        _required_text(self.text, "memory_hint.text")
        _required_text(self.memory_id, "memory_hint.memory_id")
        _sha(self.source_sha, "memory_hint.source_sha")
        object.__setattr__(
            self,
            "evidence_refs",
            _refs(tuple(self.evidence_refs), "memory_hint.evidence_refs"),
        )
        _optional_text(self.occurred_at, "memory_hint.occurred_at")
        _optional_text(self.retrieved_at, "memory_hint.retrieved_at")


@dataclass(frozen=True, slots=True)
class RecallOutcome:
    status: RecallStatus
    hints: tuple[MemoryHint, ...] = ()
    latency_ms: int = 0
    error_code: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.status, RecallStatus):
            object.__setattr__(self, "status", RecallStatus(self.status))
        object.__setattr__(self, "hints", tuple(self.hints))
        if self.status is not RecallStatus.AVAILABLE and self.hints:
            raise ValueError("only AVAILABLE outcomes may contain memory hints")
        if isinstance(self.latency_ms, bool) or self.latency_ms < 0:
            raise ValueError("latency_ms must be non-negative")


@dataclass(frozen=True, slots=True)
class MemoryEvent:
    kind: MemoryEventKind
    repository_identity: str
    run_id: str
    summary: str
    evidence_refs: tuple[str, ...]
    artifact_sha: str
    contract_hash: str
    occurred_at: str
    criterion_id: str | None = None
    attempt: int | None = None
    status: str | None = None
    causal_finding: str | None = None
    event_id: str = field(init=False)
    document_id: str = field(init=False)

    def __post_init__(self) -> None:
        if not isinstance(self.kind, MemoryEventKind):
            object.__setattr__(self, "kind", MemoryEventKind(self.kind))
        _repository_identity(self.repository_identity)
        validate_identifier(self.run_id, field_name="memory.run_id")
        if self.criterion_id is not None:
            validate_identifier(self.criterion_id, field_name="memory.criterion_id")
        _required_text(self.summary, "memory.summary")
        _required_text(self.occurred_at, "memory.occurred_at")
        _optional_text(self.status, "memory.status")
        _optional_text(self.causal_finding, "memory.causal_finding")
        if self.attempt is not None and (
            isinstance(self.attempt, bool) or not isinstance(self.attempt, int) or self.attempt < 0
        ):
            raise ValueError("memory.attempt must be a non-negative integer")
        object.__setattr__(
            self,
            "evidence_refs",
            _refs(tuple(self.evidence_refs), "memory.evidence_refs"),
        )
        _sha(self.artifact_sha, "memory.artifact_sha")
        _sha(self.contract_hash, "memory.contract_hash")
        event_id = hashlib.sha256(canonical_json(self.to_payload()).encode("utf-8")).hexdigest()
        object.__setattr__(self, "event_id", event_id)
        object.__setattr__(self, "document_id", f"gauntlet:event:{event_id}")

    @property
    def tags(self) -> tuple[str, ...]:
        tags = [
            f"repo:{self.repository_identity}",
            f"run:{self.run_id}",
            f"kind:{self.kind.value}",
            f"sha:{self.artifact_sha}",
        ]
        if self.criterion_id:
            tags.append(f"criterion:{self.criterion_id}")
        if self.status:
            tags.append(f"status:{self.status}")
        return tuple(tags)

    def to_payload(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "kind": self.kind.value,
            "repository_identity": self.repository_identity,
            "run_id": self.run_id,
            "criterion_id": self.criterion_id,
            "attempt": self.attempt,
            "status": self.status,
            "summary": self.summary,
            "causal_finding": self.causal_finding,
            "evidence_refs": list(self.evidence_refs),
            "artifact_sha": self.artifact_sha,
            "contract_hash": self.contract_hash,
            "occurred_at": self.occurred_at,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            **self.to_payload(),
            "event_id": self.event_id,
            "document_id": self.document_id,
            "tags": list(self.tags),
        }
