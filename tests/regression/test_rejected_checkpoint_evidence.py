from __future__ import annotations

from gauntlet_guto.checkpoint import CheckpointManager
from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
)


RUN_ID = "rejected-checkpoint-run"
CONTRACT_HASH = "c" * 64


def _passing_manifest(revision: str, criterion_id: str) -> EvidenceManifest:
    manifest = EvidenceManifest(revision)
    manifest.add(
        EvidenceRecord(
            criterion_id=criterion_id,
            producer=Producer.COMMAND,
            invocation=f"prove {criterion_id}",
            status=EvidenceStatus.PASS,
            artifact_ref=f"artifacts/{revision}-{criterion_id}.xml",
            observed_at="2026-08-13T19:00:00Z",
            input_revision=revision,
        )
    )
    return manifest


def test_r_ver_002_rejected_regression_cannot_satisfy_current_acceptance() -> None:
    manager = CheckpointManager()

    accepted_p_sha1 = manager.consider(
        _passing_manifest("sha1", "A"),
        required_criteria=frozenset({"A"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="p",
    )
    rejected_p_sha2 = manager.consider(
        _passing_manifest("sha2", "B"),
        required_criteria=frozenset({"B"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="p",
    )
    accepted_q_sha2 = manager.consider(
        _passing_manifest("sha2", "A"),
        required_criteria=frozenset({"A"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="q",
    )

    assert accepted_p_sha1.accepted is True
    assert rejected_p_sha2.accepted is False
    assert rejected_p_sha2.reason == "candidate regresses best-known criteria: A"
    assert accepted_q_sha2.accepted is True
    assert manager.current_acceptance(
        frozenset({"A", "B"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision="sha2",
    ) == {
        "A": EvidenceStatus.PASS,
        "B": EvidenceStatus.PENDING,
    }
