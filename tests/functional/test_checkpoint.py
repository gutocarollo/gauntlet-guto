from __future__ import annotations

from gauntlet_guto.checkpoint import CheckpointManager
from gauntlet_guto.evidence import EvidenceManifest, EvidenceRecord, EvidenceStatus, Producer


RUN_ID = "checkpoint-run"
CONTRACT_HASH = "a" * 64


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
    accepted = manager.consider(
        first,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
    )

    regressive = EvidenceManifest("sha-two")
    _add(regressive, "criterion-a", EvidenceStatus.FAIL)
    rejected = manager.consider(
        regressive,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
    )

    assert accepted.accepted is True
    assert rejected.accepted is False
    assert manager.best_known(
        run_id=RUN_ID, contract_hash=CONTRACT_HASH
    ) == accepted.checkpoint


def test_r_ver_001_missing_current_revision_evidence_cannot_finalize() -> None:
    manager = CheckpointManager()
    current = EvidenceManifest("sha-current")

    decision = manager.consider(
        current,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
    )

    assert decision.accepted is False
    assert decision.reason == "pending evidence: criterion-a"
    assert manager.best_known(run_id=RUN_ID, contract_hash=CONTRACT_HASH) is None


def test_same_revision_accumulates_independent_criterion_evidence() -> None:
    manager = CheckpointManager()
    first = EvidenceManifest("sha-shared")
    _add(first, "criterion-a", EvidenceStatus.PASS)
    assert manager.consider(
        first,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    ).accepted

    second = EvidenceManifest("sha-shared")
    _add(second, "criterion-b", EvidenceStatus.PASS)
    decision = manager.consider(
        second,
        required_criteria=frozenset({"criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-b",
    )

    assert decision.accepted
    assert decision.checkpoint is not None
    assert decision.checkpoint.accepted_criteria == frozenset({"criterion-b"})
    assert set(
        manager.best_known_by_package(run_id=RUN_ID, contract_hash=CONTRACT_HASH)
    ) == {"package-a", "package-b"}
    assert manager.current_acceptance(
        frozenset({"criterion-a", "criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision="sha-shared",
    ) == {
        "criterion-a": EvidenceStatus.PASS,
        "criterion-b": EvidenceStatus.PASS,
    }


def test_new_revision_must_reprove_every_previously_accepted_criterion() -> None:
    manager = CheckpointManager()
    first = EvidenceManifest("sha-one")
    _add(first, "criterion-a", EvidenceStatus.PASS)
    manager.consider(
        first,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    )

    changed = EvidenceManifest("sha-two")
    changed.add(
        EvidenceRecord(
            criterion_id="criterion-b",
            producer=Producer.COMMAND,
            invocation="prove criterion-b",
            status=EvidenceStatus.PASS,
            artifact_ref="artifacts/criterion-b.xml",
            observed_at="2026-08-13T19:00:00Z",
            input_revision="sha-two",
        )
    )
    rejected = manager.consider(
        changed,
        required_criteria=frozenset({"criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    )

    assert rejected.accepted is False
    assert rejected.reason == "candidate regresses best-known criteria: criterion-a"


def test_old_revision_checkpoint_does_not_count_toward_current_acceptance() -> None:
    manager = CheckpointManager()
    old = EvidenceManifest("sha-one")
    _add(old, "criterion-a", EvidenceStatus.PASS)
    manager.consider(
        old,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    )

    current = EvidenceManifest("sha-two")
    current.add(
        EvidenceRecord(
            criterion_id="criterion-b",
            producer=Producer.COMMAND,
            invocation="prove criterion-b",
            status=EvidenceStatus.PASS,
            artifact_ref="artifacts/criterion-b.xml",
            observed_at="2026-08-13T19:00:00Z",
            input_revision="sha-two",
        )
    )
    manager.consider(
        current,
        required_criteria=frozenset({"criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-b",
    )

    assert manager.current_acceptance(
        frozenset({"criterion-a", "criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision="sha-two",
    ) == {
        "criterion-a": EvidenceStatus.PENDING,
        "criterion-b": EvidenceStatus.PASS,
    }


def test_failed_recheck_invalidates_current_acceptance_without_erasing_other_package() -> None:
    manager = CheckpointManager()
    first = EvidenceManifest("sha-shared")
    _add(first, "criterion-a", EvidenceStatus.PASS)
    manager.consider(
        first,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    )
    second = EvidenceManifest("sha-shared")
    _add(second, "criterion-b", EvidenceStatus.PASS)
    manager.consider(
        second,
        required_criteria=frozenset({"criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-b",
    )

    failed = EvidenceManifest("sha-shared")
    _add(failed, "criterion-a", EvidenceStatus.FAIL)
    decision = manager.consider(
        failed,
        required_criteria=frozenset({"criterion-a"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        package_id="package-a",
    )

    assert decision.accepted is False
    assert set(
        manager.best_known_by_package(run_id=RUN_ID, contract_hash=CONTRACT_HASH)
    ) == {"package-a", "package-b"}
    assert manager.current_acceptance(
        frozenset({"criterion-a", "criterion-b"}),
        run_id=RUN_ID,
        contract_hash=CONTRACT_HASH,
        input_revision="sha-shared",
    ) == {
        "criterion-a": EvidenceStatus.FAIL,
        "criterion-b": EvidenceStatus.PASS,
    }
