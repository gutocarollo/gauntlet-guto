"""Accept only current candidates that preserve every best-known hard gate."""

from __future__ import annotations

from dataclasses import dataclass

from .evidence import EvidenceManifest, EvidenceStatus


@dataclass(frozen=True, slots=True)
class Checkpoint:
    input_revision: str
    accepted_criteria: frozenset[str]
    evidence_count: int


@dataclass(frozen=True, slots=True)
class CheckpointDecision:
    accepted: bool
    reason: str
    checkpoint: Checkpoint | None


class CheckpointManager:
    def __init__(self) -> None:
        self.best_known: Checkpoint | None = None

    def consider(
        self,
        manifest: EvidenceManifest,
        *,
        required_criteria: frozenset[str],
    ) -> CheckpointDecision:
        failed = sorted(
            criterion_id
            for criterion_id in required_criteria
            if manifest.status_for(criterion_id) is EvidenceStatus.FAIL
        )
        if failed:
            return CheckpointDecision(
                False,
                f"hard failure: {', '.join(failed)}",
                self.best_known,
            )

        passed = manifest.passed()
        if self.best_known and not self.best_known.accepted_criteria.issubset(passed):
            lost = sorted(self.best_known.accepted_criteria - passed)
            return CheckpointDecision(
                False,
                f"candidate regresses best-known criteria: {', '.join(lost)}",
                self.best_known,
            )
        missing = sorted(required_criteria - passed)
        if missing:
            return CheckpointDecision(
                False,
                f"pending evidence: {', '.join(missing)}",
                self.best_known,
            )

        checkpoint = Checkpoint(
            input_revision=manifest.input_revision,
            accepted_criteria=passed,
            evidence_count=len(manifest.records),
        )
        self.best_known = checkpoint
        return CheckpointDecision(True, "all required current evidence passed", checkpoint)
