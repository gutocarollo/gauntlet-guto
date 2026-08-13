"""No-op baseline used unless memory is explicitly configured."""

from __future__ import annotations

from .contracts import MemoryEvent, MemoryQuery, RecallOutcome, RecallStatus


class NullMemory:
    async def recall(self, query: MemoryQuery) -> RecallOutcome:
        if not isinstance(query, MemoryQuery):
            raise TypeError("query must be a MemoryQuery")
        return RecallOutcome(status=RecallStatus.DISABLED)

    def enqueue(self, event: MemoryEvent) -> None:
        if not isinstance(event, MemoryEvent):
            raise TypeError("event must be a MemoryEvent")
        return None
