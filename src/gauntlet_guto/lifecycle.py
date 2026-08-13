"""Lifecycle seam where optional memory observes, but never governs, a run."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from .checkpoint import CheckpointDecision
from .config import MemoryConfig
from .memory.contracts import MemoryEvent, MemoryQuery, RecallOutcome
from .memory.facade import MemoryFacade
from .memory.flusher import FlushReport, MemoryFlusher
from .memory.outbox import MemoryOutbox, OutboxStatus
from .memory.policy import MemoryCurationPolicy
from .memory.transports.hindsight_mcp import RecallTransport, RetainTransport


class MemoryLifecycleStatus(StrEnum):
    DISABLED = "DISABLED"
    SKIPPED = "SKIPPED"
    QUEUED = "QUEUED"
    DEGRADED = "DEGRADED"


@dataclass(frozen=True, slots=True)
class MemoryLifecycleResult:
    status: MemoryLifecycleStatus
    event_id: str | None = None
    error_code: str | None = None
    blocking: bool = False


@dataclass(frozen=True, slots=True)
class MemoryTelemetry:
    enabled: bool
    pending: int
    inflight: int
    delivered: int
    blocking: bool = False


class MemoryLifecycle:
    """Composite MemoryPort with local enqueue and bounded optional recall."""

    def __init__(
        self,
        config: MemoryConfig | None = None,
        *,
        outbox: MemoryOutbox | None = None,
        outbox_path: str | Path = ".gauntlet/state/memory.sqlite3",
        recall_transport: RecallTransport | None = None,
        policy: MemoryCurationPolicy | None = None,
    ) -> None:
        self.config = config or MemoryConfig()
        self._outbox = outbox
        self._outbox_path = Path(outbox_path)
        self._facade = MemoryFacade(self.config, transport=recall_transport)
        self._policy = policy or MemoryCurationPolicy()

    async def recall(self, query: MemoryQuery) -> RecallOutcome:
        return await self._facade.recall(query)

    def enqueue(self, event: MemoryEvent) -> str | None:
        if not self.config.enabled:
            return None
        receipt = self._get_outbox().enqueue(
            event,
            bank_id=self.config.bank_id(event.repository_identity),
        )
        return receipt.document_id

    def after_checkpoint(
        self,
        decision: CheckpointDecision,
        event_input: Mapping[str, Any],
    ) -> MemoryLifecycleResult:
        if not self.config.enabled:
            return MemoryLifecycleResult(MemoryLifecycleStatus.DISABLED)
        if not decision.accepted:
            return MemoryLifecycleResult(MemoryLifecycleStatus.SKIPPED)
        try:
            event = self._policy.curate(event_input)
            self.enqueue(event)
        except Exception as error:
            return MemoryLifecycleResult(
                MemoryLifecycleStatus.DEGRADED,
                error_code=self._local_error_code(error),
            )
        return MemoryLifecycleResult(MemoryLifecycleStatus.QUEUED, event_id=event.event_id)

    async def flush(
        self,
        *,
        transport: RetainTransport | None = None,
        limit: int = 20,
    ) -> FlushReport:
        if not self.config.enabled:
            return FlushReport(0, 0, 0, 0)
        if transport is None:
            from .memory.transports.hindsight_mcp import HindsightMCPTransport

            transport = HindsightMCPTransport(self.config.endpoint)
        return await MemoryFlusher(self._get_outbox(), transport=transport).flush(limit=limit)

    def telemetry(self) -> MemoryTelemetry:
        if not self.config.enabled or self._outbox is None and not self._outbox_path.exists():
            return MemoryTelemetry(self.config.enabled, 0, 0, 0)
        counts = self._get_outbox().counts()
        return MemoryTelemetry(
            enabled=True,
            pending=counts[OutboxStatus.PENDING],
            inflight=counts[OutboxStatus.INFLIGHT],
            delivered=counts[OutboxStatus.DELIVERED],
        )

    def _get_outbox(self) -> MemoryOutbox:
        if self._outbox is None:
            self._outbox = MemoryOutbox(self._outbox_path)
        return self._outbox

    @staticmethod
    def _local_error_code(error: Exception) -> str:
        if isinstance(error, (TypeError, ValueError)):
            return "CURATION_ERROR"
        if isinstance(error, OSError):
            return type(error).__name__[:64]
        return "LOCAL_MEMORY_ERROR"
