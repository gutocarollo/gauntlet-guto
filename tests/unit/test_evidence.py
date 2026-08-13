from __future__ import annotations

import pytest

from gauntlet_guto.evidence import (
    EvidenceManifest,
    EvidenceRecord,
    EvidenceStatus,
    Producer,
    verification_order,
)


def _record(
    criterion_id: str,
    status: EvidenceStatus,
    *,
    producer: Producer = Producer.COMMAND,
    hard: bool = True,
    revision: str = "sha-one",
) -> EvidenceRecord:
    return EvidenceRecord(
        criterion_id=criterion_id,
        producer=producer,
        invocation="pytest -q",
        status=status,
        artifact_ref=f"artifacts/{criterion_id}.xml",
        observed_at="2026-08-13T19:00:00Z",
        input_revision=revision,
        hard=hard,
    )


def test_f_ver_001_pass_closes_criterion_and_failure_creates_targeted_repair() -> None:
    manifest = EvidenceManifest("sha-one")
    manifest.add(_record("passes", EvidenceStatus.PASS))
    manifest.add(_record("broken", EvidenceStatus.FAIL))

    assert manifest.status_for("passes") is EvidenceStatus.PASS
    assert manifest.status_for("broken") is EvidenceStatus.FAIL
    repairs = manifest.repair_packages()
    assert [item.id for item in repairs] == ["repair-broken"]
    assert repairs[0].acceptance_ids == ("broken",)


def test_q_ver_001_manifest_rejects_stale_revision_and_prose_without_artifact() -> None:
    manifest = EvidenceManifest("sha-current")

    with pytest.raises(ValueError, match="input revision"):
        manifest.add(_record("criterion", EvidenceStatus.PASS, revision="sha-old"))
    with pytest.raises(ValueError, match="artifact_ref"):
        EvidenceRecord(
            criterion_id="criterion",
            producer=Producer.CRITIC,
            invocation="agent says it works",
            status=EvidenceStatus.PASS,
            artifact_ref="",
            observed_at="2026-08-13T19:00:00Z",
            input_revision="sha-current",
            hard=False,
        )


def test_hard_failure_cannot_be_overridden_by_critic_pass() -> None:
    manifest = EvidenceManifest("sha-one")
    manifest.add(_record("criterion", EvidenceStatus.FAIL))
    manifest.add(
        _record(
            "criterion",
            EvidenceStatus.PASS,
            producer=Producer.CRITIC,
            hard=False,
        )
    )

    assert manifest.status_for("criterion") is EvidenceStatus.FAIL


def test_deterministic_verifiers_are_ordered_before_critic() -> None:
    result = verification_order(
        [Producer.CRITIC, Producer.BROWSER, Producer.COMMAND, Producer.QUERY]
    )

    assert result == (
        Producer.COMMAND,
        Producer.QUERY,
        Producer.BROWSER,
        Producer.CRITIC,
    )
