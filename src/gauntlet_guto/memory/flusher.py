"""Explicit, non-critical delivery of already-persisted memory events."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
import time

from .outbox import MemoryOutbox, OutboxStatus
from .transports.hindsight_mcp import RetainTransport


@dataclass(frozen=True, slots=True)
class MemoryLogEntry:
    event_id: str
    status: str
    latency_ms: int
    error_code: str | None = None


@dataclass(frozen=True, slots=True)
class FlushReport:
    attempted: int
    delivered: int
    failed: int
    pending: int


class MemoryFlusher:
    def __init__(
        self,
        outbox: MemoryOutbox,
        *,
        transport: RetainTransport,
        logger: Callable[[MemoryLogEntry], None] | None = None,
        operation_timeout_seconds: float = 10,
        retry_delay_seconds: float = 5,
    ) -> None:
        self.outbox = outbox
        self.transport = transport
        self.logger = logger
        self.operation_timeout_seconds = operation_timeout_seconds
        self.retry_delay_seconds = retry_delay_seconds

    async def flush(self, *, limit: int = 20) -> FlushReport:
        records = self.outbox.claim(limit=limit)
        delivered = 0
        failed = 0
        known_banks: set[str] = set()
        for record in records:
            started = time.monotonic()
            try:
                if record.bank_id not in known_banks:
                    await asyncio.wait_for(
                        self.transport.create_bank(record.bank_id),
                        timeout=self.operation_timeout_seconds,
                    )
                    known_banks.add(record.bank_id)
                await asyncio.wait_for(
                    self.transport.retain_event(record.bank_id, record.payload),
                    timeout=self.operation_timeout_seconds,
                )
            except Exception as error:
                failed += 1
                error_code = self._error_code(error)
                self.outbox.mark_pending(
                    record.event_id,
                    error_code=error_code,
                    retry_delay_seconds=self.retry_delay_seconds,
                )
                self._emit(
                    MemoryLogEntry(
                        record.event_id,
                        OutboxStatus.PENDING.value,
                        self._latency(started),
                        error_code,
                    )
                )
                continue
            self.outbox.mark_delivered(record.event_id)
            delivered += 1
            self._emit(
                MemoryLogEntry(
                    record.event_id,
                    OutboxStatus.DELIVERED.value,
                    self._latency(started),
                )
            )
        pending = self.outbox.counts()[OutboxStatus.PENDING]
        return FlushReport(len(records), delivered, failed, pending)

    def _emit(self, entry: MemoryLogEntry) -> None:
        if self.logger is None:
            return
        try:
            self.logger(entry)
        except Exception:
            return

    @staticmethod
    def _latency(started: float) -> int:
        return max(0, round((time.monotonic() - started) * 1_000))

    @staticmethod
    def _error_code(error: Exception) -> str:
        if isinstance(error, TimeoutError):
            return "TimeoutError"
        if isinstance(error, OSError):
            return type(error).__name__[:64]
        return "RemoteError"
