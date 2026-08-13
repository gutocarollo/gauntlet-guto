"""Small port that keeps memory optional at the lifecycle boundary."""

from __future__ import annotations

from typing import Protocol

from .contracts import MemoryEvent, MemoryQuery, RecallOutcome


class MemoryPort(Protocol):
    async def recall(self, query: MemoryQuery) -> RecallOutcome: ...

    def enqueue(self, event: MemoryEvent) -> str | None: ...
