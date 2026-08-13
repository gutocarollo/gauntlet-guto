"""Injectable monotonic clock and the fixed two-hour run deadline."""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Protocol

from .contracts import DEFAULT_BUDGET_SECONDS


class Clock(Protocol):
    def now(self) -> float: ...


class SystemClock:
    def now(self) -> float:
        return time.monotonic()


@dataclass(frozen=True, slots=True)
class Deadline:
    started_at: float
    budget_seconds: int = DEFAULT_BUDGET_SECONDS

    def remaining(self, clock: Clock) -> float:
        return max(0.0, self.budget_seconds - (clock.now() - self.started_at))

    def expired(self, clock: Clock) -> bool:
        return self.remaining(clock) <= 0

    def action_timeout(self, clock: Clock, requested_seconds: float) -> float:
        if requested_seconds < 0:
            raise ValueError("requested timeout must not be negative")
        return min(requested_seconds, self.remaining(clock))
