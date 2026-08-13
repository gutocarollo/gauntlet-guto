"""Per-run circuit breaker for an optional memory dependency."""

from __future__ import annotations

from threading import Lock


class CircuitBreaker:
    def __init__(self, *, failure_threshold: int = 2) -> None:
        if failure_threshold != 2:
            raise ValueError("failure_threshold is fixed at 2 for the MVP")
        self.failure_threshold = failure_threshold
        self._failures: dict[str, int] = {}
        self._lock = Lock()

    def is_open(self, run_id: str) -> bool:
        with self._lock:
            return self._failures.get(run_id, 0) >= self.failure_threshold

    def record_failure(self, run_id: str) -> None:
        with self._lock:
            self._failures[run_id] = self._failures.get(run_id, 0) + 1

    def record_success(self, run_id: str) -> None:
        with self._lock:
            self._failures.pop(run_id, None)
