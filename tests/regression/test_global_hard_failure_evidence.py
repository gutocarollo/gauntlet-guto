from __future__ import annotations

from gauntlet_guto.checkpoint import CheckpointManager
from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
)


RUN_ID = "hard-failure-run"
CONTRACT_HASH = "b" * 64


def _manifest(
    revision: str, *statuses: tuple[str, EvidenceStatus]
) -> EvidenceManifest:
    manifest = EvidenceManifest(revision)
    for criterion_id, status in statuses:
        manifest.add(
            EvidenceRecord(
                criterion_id=criterion_id,
                producer=Producer.COMMAND,
                invocation=f"prove {criterion_id}",
                status=status,
                artifact_ref=f"artifacts/{revision}-{criterion_id}-{status}.xml",
                observed_at="2026-08-13T19:00:00Z",
                input_revision=revision,
            )
        )
    return manifest


def test_r_ver_003_hard_failure_is_global_to_revision_and_criterion() -> None:
    manager = CheckpointManager()
    revision = "sha2"

    accepted_a = manager.consider(
        _manifest(revision, ("A", EvidenceStatus.PASS)),
        required_criteria=frozenset({"A"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    )
    rejected_repair = manager.consider(
        _manifest(revision, ("A", EvidenceStatus.FAIL)),
        required_criteria=frozenset({"A"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="repair-a",
    )
    accepted_b = manager.consider(
        _manifest(revision, ("B", EvidenceStatus.PASS)),
        required_criteria=frozenset({"B"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-b",
    )

    current = manager.current_acceptance(
        frozenset({"A", "B"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision=revision,
    )
    assert accepted_a.accepted is True
    assert rejected_repair.accepted is False
    assert accepted_b.accepted is True
    assert current == {"A": EvidenceStatus.FAIL, "B": EvidenceStatus.PASS}
    assert not all(status is EvidenceStatus.PASS for status in current.values())


def test_r_ver_004_accepted_recheck_clears_failure_without_leaking_rejected_passes() -> None:
    manager = CheckpointManager()
    revision = "sha2"

    rejected_repair = manager.consider(
        _manifest(
            revision,
            ("A", EvidenceStatus.FAIL),
            ("unrelated-positive", EvidenceStatus.PASS),
        ),
        required_criteria=frozenset({"A", "unrelated-positive"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="repair-a",
    )
    before_recheck = manager.current_acceptance(
        frozenset({"A", "unrelated-positive"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision=revision,
    )
    accepted_recheck = manager.consider(
        _manifest(revision, ("A", EvidenceStatus.PASS)),
        required_criteria=frozenset({"A"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="recheck-a",
    )

    assert rejected_repair.accepted is False
    assert before_recheck == {
        "A": EvidenceStatus.FAIL,
        "unrelated-positive": EvidenceStatus.PENDING,
    }
    assert accepted_recheck.accepted is True
    assert manager.current_acceptance(
        frozenset({"A", "unrelated-positive"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision=revision,
    ) == {
        "A": EvidenceStatus.PASS,
        "unrelated-positive": EvidenceStatus.PENDING,
    }
