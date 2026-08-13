from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import hashlib
from pathlib import Path

from gauntlet_guto.checkpoint import CheckpointDecision
from gauntlet_guto.config import MemoryConfig
from gauntlet_guto.lifecycle import MemoryLifecycle, MemoryLifecycleStatus
from gauntlet_guto.memory.contracts import MemoryEventKind
from gauntlet_guto.memory.flusher import MemoryFlusher
from gauntlet_guto.memory.outbox import MemoryOutbox, OutboxStatus
from gauntlet_guto.memory.policy import MemoryCurationPolicy


SHA_ONE = "1" * 64
SHA_TWO = "2" * 64


def _event_input(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "kind": MemoryEventKind.CHECKPOINT_ACCEPTED.value,
        "repository_identity": "gutocarollo/gauntlet-guto",
        "run_id": "run-one",
        "criterion_id": "criterion-one",
        "status": "accepted",
        "summary": "Current deterministic evidence passed.",
        "causal_finding": "The bounded change satisfied the criterion.",
        "evidence_refs": ["artifacts/evidence/T16/junit.xml"],
        "artifact_sha": SHA_ONE,
        "contract_hash": SHA_TWO,
        "occurred_at": "2026-08-13T20:20:00Z",
    }
    value.update(overrides)
    return value


@dataclass
class FakeRetainTransport:
    fail: bool = False
    calls: list[tuple[str, object]] = field(default_factory=list)

    async def create_bank(self, bank_id: str) -> object:
        self.calls.append(("create_bank", bank_id))
        if self.fail:
            raise OSError("secret endpoint and payload must not leak")
        return {"ok": True}

    async def retain_event(self, bank_id: str, payload: object) -> object:
        self.calls.append(("retain", (bank_id, payload)))
        if self.fail:
            raise OSError("secret endpoint and payload must not leak")
        return {"operation_id": "operation-one"}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_f_out_001_one_hundred_concurrent_enqueues_are_one_restart_safe_row(
    tmp_path: Path,
) -> None:
    database = tmp_path / "state" / "memory.sqlite3"
    event = MemoryCurationPolicy().curate(_event_input())
    outbox = MemoryOutbox(database)

    with ThreadPoolExecutor(max_workers=16) as executor:
        receipts = tuple(
            executor.map(
                lambda _: outbox.enqueue(
                    event,
                    bank_id="gauntlet-guto::gutocarollo/gauntlet-guto",
                ),
                range(100),
            )
        )

    restarted = MemoryOutbox(database)
    records = restarted.list_records()
    assert sum(receipt.created for receipt in receipts) == 1
    assert len(records) == 1
    assert records[0].event_id == event.event_id
    assert records[0].document_id == event.document_id
    assert records[0].status is OutboxStatus.PENDING


def test_enqueue_is_local_and_network_begins_only_during_flush(tmp_path: Path) -> None:
    event = MemoryCurationPolicy().curate(_event_input())
    outbox = MemoryOutbox(tmp_path / "memory.sqlite3")
    transport = FakeRetainTransport()
    flusher = MemoryFlusher(outbox, transport=transport)

    outbox.enqueue(
        event,
        bank_id="gauntlet-guto::gutocarollo/gauntlet-guto",
    )
    assert transport.calls == []

    report = asyncio.run(flusher.flush())
    assert report.delivered == 1
    assert [name for name, _ in transport.calls] == ["create_bank", "retain"]


def test_remote_failure_preserves_pending_and_recovery_drains_it(tmp_path: Path) -> None:
    event = MemoryCurationPolicy().curate(_event_input())
    outbox = MemoryOutbox(tmp_path / "memory.sqlite3")
    outbox.enqueue(
        event,
        bank_id="gauntlet-guto::gutocarollo/gauntlet-guto",
    )
    log_entries = []

    failed = asyncio.run(
        MemoryFlusher(
            outbox,
            transport=FakeRetainTransport(fail=True),
            logger=log_entries.append,
            retry_delay_seconds=0,
        ).flush()
    )

    assert failed.delivered == 0
    assert failed.failed == 1
    assert outbox.list_records()[0].status is OutboxStatus.PENDING
    assert log_entries[0].event_id == event.event_id
    assert log_entries[0].status == "pending"
    assert log_entries[0].error_code == "OSError"
    assert "secret" not in repr(log_entries[0])

    recovered = asyncio.run(
        MemoryFlusher(outbox, transport=FakeRetainTransport()).flush()
    )
    assert recovered.delivered == 1
    assert outbox.list_records()[0].status is OutboxStatus.DELIVERED


def test_lifecycle_enqueues_only_an_accepted_checkpoint_and_is_non_blocking(
    tmp_path: Path,
) -> None:
    outbox = MemoryOutbox(tmp_path / "memory.sqlite3")
    lifecycle = MemoryLifecycle(
        MemoryConfig(enabled=True),
        outbox=outbox,
    )
    rejected = CheckpointDecision(False, "pending evidence", None)
    accepted = CheckpointDecision(True, "passed", None)

    skipped = lifecycle.after_checkpoint(rejected, _event_input())
    queued = lifecycle.after_checkpoint(accepted, _event_input())

    assert skipped.status is MemoryLifecycleStatus.SKIPPED
    assert queued.status is MemoryLifecycleStatus.QUEUED
    assert queued.blocking is False
    assert outbox.counts()[OutboxStatus.PENDING] == 1


def test_r_out_001_memory_never_modifies_authoritative_artifacts(tmp_path: Path) -> None:
    authority = tmp_path / "run"
    authority.mkdir()
    files = []
    for name, content in (
        ("request.txt", "verbatim request"),
        ("state.json", '{"status":"ACTIVE"}'),
        ("evidence.json", '{"criterion":"PASS"}'),
    ):
        path = authority / name
        path.write_text(content, encoding="utf-8")
        files.append(path)
    before = {path.name: _sha(path) for path in files}
    outbox = MemoryOutbox(tmp_path / "state" / "memory.sqlite3")
    lifecycle = MemoryLifecycle(MemoryConfig(enabled=True), outbox=outbox)

    result = lifecycle.after_checkpoint(
        CheckpointDecision(True, "passed", None),
        _event_input(),
    )
    after = {path.name: _sha(path) for path in files}

    assert result.blocking is False
    assert before == after
    assert lifecycle.telemetry().blocking is False


def test_disabled_lifecycle_is_a_null_baseline_and_writes_nothing(tmp_path: Path) -> None:
    database = tmp_path / "memory.sqlite3"
    lifecycle = MemoryLifecycle(MemoryConfig(enabled=False))

    result = lifecycle.after_checkpoint(
        CheckpointDecision(True, "passed", None),
        _event_input(),
    )

    assert result.status is MemoryLifecycleStatus.DISABLED
    assert result.blocking is False
    assert database.exists() is False
