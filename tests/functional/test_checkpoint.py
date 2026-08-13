from __future__ import annotations

from gauntlet_guto.checkpoint import CheckpointManager
from gauntlet_guto.evidence import EvidenceManifest, EvidenceRecord, EvidenceStatus, Producer


def _add(manifest: EvidenceManifest, criterion_id: str, status: EvidenceStatus) -> None:
    manifest.add(
        EvidenceRecord(
            criterion_id=criterion_id,
            producer=Producer.COMMAND,
            invocation=f"prove {criterion_id}",
            status=status,
            artifact_ref=f"artifacts/{criterion_id}.xml",
            observed_at="2026-08-13T19:00:00Z",
            input_revision=manifest.input_revision,
        )
    )


def test_current_pass_is_checkpointed_but_regression_does_not_replace_best_known() -> None:
    manager = CheckpointManager()
    first = EvidenceManifest("sha-one")
    _add(first, "criterion-a", EvidenceStatus.PASS)
    accepted = manager.consider(first, required_criteria=frozenset({"criterion-a"}))

    regressive = EvidenceManifest("sha-two")
    _add(regressive, "criterion-a", EvidenceStatus.FAIL)
    rejected = manager.consider(regressive, required_criteria=frozenset({"criterion-a"}))

    assert accepted.accepted is True
    assert rejected.accepted is False
    assert manager.best_known == accepted.checkpoint


def test_r_ver_001_missing_current_revision_evidence_cannot_finalize() -> None:
    manager = CheckpointManager()
    current = EvidenceManifest("sha-current")

    decision = manager.consider(
        current,
        required_criteria=frozenset({"criterion-a"}),
    )

    assert decision.accepted is False
    assert decision.reason == "pending evidence: criterion-a"
    assert manager.best_known is None
