from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path

from gauntlet_guto.adapters.guto import GutoAdapter
from gauntlet_guto.checkpoint import CheckpointDecision
from gauntlet_guto.config import MemoryConfig
from gauntlet_guto.contracts import (
    Criterion,
    ProofContract,
    RunContract,
    RunState,
    RunStatus,
)
from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
)
from gauntlet_guto.lifecycle import MemoryLifecycle, MemoryLifecycleStatus
from gauntlet_guto.loop import CheckpointObserver, SoloLoop, SoloLoopResult, WorkResult
from gauntlet_guto.memory.contracts import MemoryEventKind, MemoryQuery, RecallStatus
from gauntlet_guto.memory.null import NullMemory
from gauntlet_guto.memory.outbox import MemoryOutbox, OutboxStatus
from gauntlet_guto.packages import WorkPackage


ARTIFACT_SHA = "a" * 64


class _FixedClock:
    def now(self) -> float:
        return 100.0


class _TimeoutRecall:
    async def recall(self, **_: object) -> object:
        raise TimeoutError("bounded fake timeout")


class _FailedRecall:
    async def recall(self, **_: object) -> object:
        raise OSError("bounded fake transport failure")


class _FailedRetain:
    async def create_bank(self, _: str) -> object:
        raise OSError("bounded fake retain failure")

    async def retain_event(self, _: str, __: object) -> object:
        raise AssertionError("retain must not run when bank creation failed")


def _definition() -> tuple[RunContract, RunState, WorkPackage]:
    contract = RunContract(
        run_id="memory-run",
        session_id="memory-session",
        request_verbatim="Complete the deterministic criterion with optional memory.",
        objective="Prove memory is not an authority",
        criteria=(
            Criterion(
                "criterion-memory",
                "The current deterministic evidence passes",
                ProofContract(
                    "command",
                    "pytest -q tests/e2e/test_memory_degraded.py",
                    "exit code zero",
                ),
            ),
        ),
    )
    state = RunState(
        run_id=contract.run_id,
        session_id=contract.session_id,
        status=RunStatus.ACTIVE,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
        created_at="2026-08-13T21:10:00Z",
        updated_at="2026-08-13T21:10:00Z",
        approved_hash=contract.contract_hash,
        approved_version=contract.version,
        approved_at="2026-08-13T21:10:00Z",
    )
    package = WorkPackage(
        id="memory-package",
        goal="produce current deterministic evidence",
        acceptance_ids=("criterion-memory",),
    )
    return contract, state, package


def _event_input(contract: RunContract) -> dict[str, object]:
    return {
        "kind": MemoryEventKind.CHECKPOINT_ACCEPTED.value,
        "repository_identity": "gutocarollo/gauntlet-guto",
        "run_id": contract.run_id,
        "criterion_id": "criterion-memory",
        "status": "accepted",
        "summary": "Current deterministic evidence passed.",
        "causal_finding": "The candidate satisfied the current proof contract.",
        "evidence_refs": ["artifacts/evidence/e2e-memory.json"],
        "artifact_sha": ARTIFACT_SHA,
        "contract_hash": contract.contract_hash,
        "occurred_at": "2026-08-13T21:11:00Z",
    }


def _run(
    *,
    observer: CheckpointObserver | None = None,
) -> tuple[SoloLoopResult, tuple[EvidenceRecord, ...]]:
    contract, state, package = _definition()
    observed: list[EvidenceRecord] = []

    def work(_: WorkPackage, timeout_seconds: float) -> WorkResult:
        assert timeout_seconds > 0
        return WorkResult(ARTIFACT_SHA, ("artifacts/evidence/e2e-memory.json",))

    def verify(result: WorkResult, timeout_seconds: float) -> EvidenceManifest:
        assert timeout_seconds > 0
        manifest = EvidenceManifest(result.input_revision)
        record = EvidenceRecord(
            criterion_id="criterion-memory",
            producer=Producer.COMMAND,
            invocation="pytest -q tests/e2e/test_memory_degraded.py",
            status=EvidenceStatus.PASS,
            artifact_ref="artifacts/evidence/e2e-memory.json",
            observed_at="2026-08-13T21:11:00Z",
            input_revision=result.input_revision,
        )
        manifest.add(record)
        observed.append(record)
        return manifest

    loop = SoloLoop(
        GutoAdapter.discover(()),
        clock=_FixedClock(),
        checkpoint_observer=observer,
    )
    return (
        loop.run(
            contract,
            state,
            package,
            worker=work,
            verifier=verify,
            started_at=100.0,
        ),
        tuple(observed),
    )


def _core_signature(result: SoloLoopResult) -> tuple[object, ...]:
    assert result.checkpoint is not None
    assert result.outcome is not None
    return (
        result.schedule.action,
        result.schedule.package_ids,
        result.work,
        result.checkpoint,
        result.repair_packages,
        result.outcome,
        result.metrics,
        result.context_fingerprint,
    )


def _query() -> MemoryQuery:
    return MemoryQuery(
        repository_identity="gutocarollo/gauntlet-guto",
        run_id="memory-run",
        criterion_id="criterion-memory",
        text="Find a prior causal lesson for this exact criterion.",
    )


def test_f_e2e_005_r_ben_001_memory_degradation_preserves_core_result_and_evidence(
    tmp_path: Path,
) -> None:
    contract, _, _ = _definition()
    null_memory = NullMemory()
    timeout_lifecycle = MemoryLifecycle(
        MemoryConfig(enabled=True, recall_timeout_ms=10),
        outbox=MemoryOutbox(tmp_path / "timeout.sqlite3"),
        recall_transport=_TimeoutRecall(),
    )
    failed_outbox = MemoryOutbox(tmp_path / "failed.sqlite3")
    failed_lifecycle = MemoryLifecycle(
        MemoryConfig(enabled=True),
        outbox=failed_outbox,
        recall_transport=_FailedRecall(),
    )

    recall_statuses = (
        asyncio.run(null_memory.recall(_query())).status,
        asyncio.run(timeout_lifecycle.recall(_query())).status,
        asyncio.run(failed_lifecycle.recall(_query())).status,
    )
    assert recall_statuses == (
        RecallStatus.DISABLED,
        RecallStatus.TIMED_OUT,
        RecallStatus.FAILED,
    )

    baseline, baseline_evidence = _run()

    def timeout_observer(
        decision: CheckpointDecision,
        _: EvidenceManifest,
        __: WorkResult,
    ) -> object:
        return timeout_lifecycle.after_checkpoint(decision, _event_input(contract))

    def failed_observer(
        decision: CheckpointDecision,
        _: EvidenceManifest,
        __: WorkResult,
    ) -> object:
        return failed_lifecycle.after_checkpoint(decision, _event_input(contract))

    timeout_result, timeout_evidence = _run(observer=timeout_observer)
    failed_result, failed_evidence = _run(observer=failed_observer)

    def exploding_observer(
        _: CheckpointDecision,
        __: EvidenceManifest,
        ___: WorkResult,
    ) -> object:
        raise RuntimeError("derived observer unavailable")

    observer_failure, observer_failure_evidence = _run(observer=exploding_observer)

    signatures = {
        _core_signature(baseline),
        _core_signature(timeout_result),
        _core_signature(failed_result),
        _core_signature(observer_failure),
    }
    assert len(signatures) == 1
    assert baseline_evidence == timeout_evidence == failed_evidence
    assert failed_evidence == observer_failure_evidence
    assert timeout_result.observer_result is not None
    assert timeout_result.observer_result.status is MemoryLifecycleStatus.QUEUED
    assert failed_result.observer_result is not None
    assert failed_result.observer_result.status is MemoryLifecycleStatus.QUEUED
    assert observer_failure.observer_result is None

    flush = asyncio.run(failed_lifecycle.flush(transport=_FailedRetain()))
    records = failed_outbox.list_records()
    telemetry = failed_lifecycle.telemetry()

    assert flush.attempted == flush.failed == flush.pending == 1
    assert flush.delivered == 0
    assert len(records) == 1
    assert records[0].status is OutboxStatus.PENDING
    assert records[0].last_error_code == "OSError"
    assert telemetry.pending == 1
    assert telemetry.blocking is False
    assert failed_result.outcome == baseline.outcome
