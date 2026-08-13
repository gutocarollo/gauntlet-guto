"""Whitelist-based conversion from lifecycle data to derived memory events."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .contracts import MemoryEvent, MemoryEventKind


class MemoryCurationError(ValueError):
    """Raised when raw or insufficiently proven data is offered to memory."""


class MemoryCurationPolicy:
    _ALLOWED_FIELDS = frozenset(
        {
            "kind",
            "repository_identity",
            "run_id",
            "criterion_id",
            "attempt",
            "status",
            "summary",
            "causal_finding",
            "evidence_refs",
            "artifact_sha",
            "contract_hash",
            "occurred_at",
        }
    )
    _REQUIRED_FIELDS = frozenset(
        {
            "kind",
            "repository_identity",
            "run_id",
            "summary",
            "evidence_refs",
            "artifact_sha",
            "contract_hash",
            "occurred_at",
        }
    )

    def curate(self, value: Mapping[str, Any]) -> MemoryEvent:
        if not isinstance(value, Mapping):
            raise MemoryCurationError("memory event input must be a mapping")
        unknown = sorted(set(value) - self._ALLOWED_FIELDS)
        if unknown:
            raise MemoryCurationError(f"fields are not allowed in memory: {', '.join(unknown)}")
        missing = sorted(self._REQUIRED_FIELDS - set(value))
        if missing:
            raise MemoryCurationError(f"missing memory fields: {', '.join(missing)}")
        try:
            kind = MemoryEventKind(value["kind"])
        except (TypeError, ValueError) as exc:
            raise MemoryCurationError(f"memory kind is not allowed: {value.get('kind')!r}") from exc
        try:
            return MemoryEvent(
                kind=kind,
                repository_identity=value["repository_identity"],
                run_id=value["run_id"],
                criterion_id=value.get("criterion_id"),
                attempt=value.get("attempt"),
                status=value.get("status"),
                summary=value["summary"],
                causal_finding=value.get("causal_finding"),
                evidence_refs=tuple(value["evidence_refs"]),
                artifact_sha=value["artifact_sha"],
                contract_hash=value["contract_hash"],
                occurred_at=value["occurred_at"],
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise MemoryCurationError(str(exc)) from exc
