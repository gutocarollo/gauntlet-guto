"""Concurrent, restart-safe SQLite outbox for derived memory events."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import json
from pathlib import Path
import sqlite3
import time
from typing import Any, Callable

from gauntlet_guto.contracts import canonical_json

from .contracts import MemoryEvent


class OutboxStatus(StrEnum):
    PENDING = "pending"
    INFLIGHT = "inflight"
    DELIVERED = "delivered"


@dataclass(frozen=True, slots=True)
class EnqueueReceipt:
    event_id: str
    document_id: str
    created: bool
    status: OutboxStatus


@dataclass(frozen=True, slots=True)
class OutboxRecord:
    event_id: str
    bank_id: str
    document_id: str
    payload: dict[str, Any]
    status: OutboxStatus
    attempts: int
    created_at: float
    delivered_at: float | None
    last_error_code: str | None


class MemoryOutbox:
    def __init__(
        self,
        path: str | Path,
        *,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.path = Path(path)
        self._clock = clock or time.time
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS memory_outbox (
                    event_id TEXT PRIMARY KEY,
                    bank_id TEXT NOT NULL,
                    document_id TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL CHECK(status IN ('pending','inflight','delivered')),
                    attempts INTEGER NOT NULL DEFAULT 0,
                    next_attempt_at REAL NOT NULL,
                    lease_until REAL,
                    created_at REAL NOT NULL,
                    delivered_at REAL,
                    last_error_code TEXT
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS memory_outbox_ready_idx "
                "ON memory_outbox(status, next_attempt_at, created_at)"
            )

    def enqueue(self, event: MemoryEvent, *, bank_id: str) -> EnqueueReceipt:
        if not isinstance(event, MemoryEvent):
            raise TypeError("event must be a MemoryEvent")
        if not isinstance(bank_id, str) or not bank_id.strip():
            raise ValueError("bank_id must be non-empty")
        separator, repository_identity = bank_id.partition("::")[1:]
        if not separator or repository_identity != event.repository_identity:
            raise ValueError("bank_id must be derived from event.repository_identity")
        now = float(self._clock())
        with self._connect() as connection:
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO memory_outbox (
                    event_id, bank_id, document_id, payload_json, status,
                    next_attempt_at, created_at
                ) VALUES (?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    event.event_id,
                    bank_id,
                    event.document_id,
                    canonical_json(event.to_dict()),
                    now,
                    now,
                ),
            )
            created = cursor.rowcount == 1
            row = connection.execute(
                "SELECT status FROM memory_outbox WHERE event_id = ?",
                (event.event_id,),
            ).fetchone()
        assert row is not None
        return EnqueueReceipt(
            event_id=event.event_id,
            document_id=event.document_id,
            created=created,
            status=OutboxStatus(row["status"]),
        )

    def claim(self, *, limit: int = 20, lease_seconds: float = 60) -> tuple[OutboxRecord, ...]:
        if limit < 1:
            return ()
        now = float(self._clock())
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                """
                SELECT event_id FROM memory_outbox
                WHERE (status = 'pending' AND next_attempt_at <= ?)
                   OR (status = 'inflight' AND lease_until <= ?)
                ORDER BY created_at, event_id
                LIMIT ?
                """,
                (now, now, limit),
            ).fetchall()
            event_ids = tuple(row["event_id"] for row in rows)
            if event_ids:
                placeholders = ",".join("?" for _ in event_ids)
                connection.execute(
                    f"UPDATE memory_outbox SET status = 'inflight', attempts = attempts + 1, "
                    f"lease_until = ? WHERE event_id IN ({placeholders})",
                    (now + lease_seconds, *event_ids),
                )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
        return self._records_for(event_ids)

    def mark_delivered(self, event_id: str) -> None:
        now = float(self._clock())
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE memory_outbox
                SET status = 'delivered', delivered_at = ?, lease_until = NULL,
                    last_error_code = NULL
                WHERE event_id = ?
                """,
                (now, event_id),
            )

    def mark_pending(
        self,
        event_id: str,
        *,
        error_code: str,
        retry_delay_seconds: float,
    ) -> None:
        now = float(self._clock())
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE memory_outbox
                SET status = 'pending', next_attempt_at = ?, lease_until = NULL,
                    last_error_code = ?
                WHERE event_id = ?
                """,
                (now + max(0, retry_delay_seconds), error_code[:64], event_id),
            )

    def list_records(self) -> tuple[OutboxRecord, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM memory_outbox ORDER BY created_at, event_id"
            ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    def counts(self) -> dict[OutboxStatus, int]:
        result = {status: 0 for status in OutboxStatus}
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT status, COUNT(*) AS count FROM memory_outbox GROUP BY status"
            ).fetchall()
        for row in rows:
            result[OutboxStatus(row["status"])] = row["count"]
        return result

    def _records_for(self, event_ids: tuple[str, ...]) -> tuple[OutboxRecord, ...]:
        if not event_ids:
            return ()
        placeholders = ",".join("?" for _ in event_ids)
        with self._connect() as connection:
            rows = connection.execute(
                f"SELECT * FROM memory_outbox WHERE event_id IN ({placeholders}) "
                "ORDER BY created_at, event_id",
                event_ids,
            ).fetchall()
        return tuple(self._from_row(row) for row in rows)

    @staticmethod
    def _from_row(row: sqlite3.Row) -> OutboxRecord:
        payload = json.loads(row["payload_json"])
        if not isinstance(payload, dict):
            raise ValueError("outbox payload must be a JSON object")
        return OutboxRecord(
            event_id=row["event_id"],
            bank_id=row["bank_id"],
            document_id=row["document_id"],
            payload=payload,
            status=OutboxStatus(row["status"]),
            attempts=row["attempts"],
            created_at=row["created_at"],
            delivered_at=row["delivered_at"],
            last_error_code=row["last_error_code"],
        )
