"""Fail-open facade that bounds recall and treats every result as history."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
import json
import time
from typing import Any

from gauntlet_guto.config import MemoryConfig

from .circuit_breaker import CircuitBreaker
from .contracts import MemoryHint, MemoryQuery, RecallOutcome, RecallStatus
from .transports.hindsight_mcp import RecallTransport


class MemoryFacade:
    def __init__(
        self,
        config: MemoryConfig | None = None,
        *,
        transport: RecallTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self.config = config or MemoryConfig()
        self.breaker = breaker or CircuitBreaker(
            failure_threshold=self.config.failure_threshold
        )
        if transport is None and self.config.enabled:
            from .transports.hindsight_mcp import HindsightMCPTransport

            transport = HindsightMCPTransport(
                self.config.endpoint,
                timeout_ms=self.config.recall_timeout_ms,
            )
        self.transport = transport

    async def recall(self, query: MemoryQuery) -> RecallOutcome:
        if not isinstance(query, MemoryQuery):
            raise TypeError("query must be a MemoryQuery")
        if not self.config.enabled or self.transport is None:
            return RecallOutcome(RecallStatus.DISABLED)
        breaker_key = self._breaker_key(query)
        if self.breaker.is_open(breaker_key):
            return RecallOutcome(RecallStatus.CIRCUIT_OPEN)

        started = time.monotonic()
        try:
            payload = await asyncio.wait_for(
                self.transport.recall(
                    bank_id=self.config.bank_id(query.repository_identity),
                    query=query.text,
                    tags=query.tags,
                    tags_match="all_strict",
                    budget="low",
                    max_tokens=min(query.max_tokens, self.config.recall_max_tokens, 1_000),
                    types=("world", "experience", "observation"),
                    prefer_observations=False,
                ),
                timeout=self.config.recall_timeout_ms / 1_000,
            )
        except TimeoutError:
            self.breaker.record_failure(breaker_key)
            return RecallOutcome(
                RecallStatus.TIMED_OUT,
                latency_ms=self._latency(started),
                error_code="TIMEOUT",
            )
        except Exception:
            self.breaker.record_failure(breaker_key)
            return RecallOutcome(
                RecallStatus.FAILED,
                latency_ms=self._latency(started),
                error_code="TRANSPORT_ERROR",
            )

        try:
            hints = self._parse_hints(
                payload,
                byte_budget=min(query.max_tokens, self.config.recall_max_tokens, 1_000),
            )
        except (KeyError, TypeError, ValueError, json.JSONDecodeError):
            self.breaker.record_failure(breaker_key)
            return RecallOutcome(
                RecallStatus.FAILED,
                latency_ms=self._latency(started),
                error_code="INVALID_PAYLOAD",
            )

        self.breaker.record_success(breaker_key)
        return RecallOutcome(
            RecallStatus.AVAILABLE if hints else RecallStatus.EMPTY,
            hints=hints,
            latency_ms=self._latency(started),
        )

    @staticmethod
    def _latency(started: float) -> int:
        return max(0, round((time.monotonic() - started) * 1_000))

    @staticmethod
    def _breaker_key(query: MemoryQuery) -> str:
        return f"{query.repository_identity}\x1f{query.run_id}"

    @classmethod
    def _memory_items(cls, payload: object) -> Sequence[object]:
        if isinstance(payload, str):
            return cls._memory_items(json.loads(payload))
        if isinstance(payload, list):
            return payload
        if not isinstance(payload, Mapping):
            raise TypeError("recall payload must be a mapping or list")
        for key in ("memories", "results", "items"):
            value = payload.get(key)
            if isinstance(value, list):
                return value
        if "result" in payload:
            return cls._memory_items(payload["result"])
        raise ValueError("recall payload contains no memory list")

    @classmethod
    def _parse_hints(cls, payload: object, *, byte_budget: int) -> tuple[MemoryHint, ...]:
        remaining = byte_budget
        hints: list[MemoryHint] = []
        for item in cls._memory_items(payload):
            if remaining <= 0:
                break
            if not isinstance(item, Mapping):
                raise TypeError("memory item must be a mapping")
            metadata = item.get("metadata", {})
            if not isinstance(metadata, Mapping):
                raise TypeError("memory metadata must be a mapping")
            text = item.get("text", item.get("content"))
            memory_id = item.get("memory_id", item.get("id"))
            source_sha = metadata.get("artifact_sha", metadata.get("source_sha"))
            evidence_refs = metadata.get("evidence_refs")
            if isinstance(evidence_refs, str):
                evidence_refs = json.loads(evidence_refs)
            if not isinstance(text, str) or not isinstance(memory_id, str):
                raise ValueError("memory item lacks text or id")
            if not isinstance(source_sha, str) or not isinstance(evidence_refs, list):
                raise ValueError("memory item lacks source provenance")
            bounded_text = cls._truncate_utf8(text, remaining)
            if not bounded_text:
                break
            remaining -= len(bounded_text.encode("utf-8"))
            hints.append(
                MemoryHint(
                    text=bounded_text,
                    memory_id=memory_id,
                    source_sha=source_sha,
                    evidence_refs=tuple(evidence_refs),
                    occurred_at=item.get("occurred_at"),
                )
            )
        return tuple(hints)

    @staticmethod
    def _truncate_utf8(text: str, max_bytes: int) -> str:
        encoded = text.encode("utf-8")
        if len(encoded) <= max_bytes:
            return text
        return encoded[:max_bytes].decode("utf-8", errors="ignore").rstrip()
