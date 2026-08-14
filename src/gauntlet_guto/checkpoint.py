"""Accept only current candidates that preserve every best-known hard gate."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Mapping

from .evidence import EvidenceManifest, EvidenceRecord, EvidenceStatus


@dataclass(frozen=True, slots=True)
class Checkpoint:
    run_id: str
    contract_hash: str
    package_id: str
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
        self._best_known_by_scope: dict[
            tuple[str, str], dict[str, Checkpoint]
        ] = {}
        self._evidence_by_scope_revision: dict[
            tuple[str, str, str], dict[str, tuple[EvidenceRecord, ...]]
        ] = {}

    @staticmethod
    def _scope_key(*, run_id: str, contract_hash: str) -> tuple[str, str]:
        if not run_id.strip():
            raise ValueError("run_id must not be empty")
        if not contract_hash.strip():
            raise ValueError("contract_hash must not be empty")
        return run_id, contract_hash

    def best_known(
        self,
        *,
        run_id: str,
        contract_hash: str,
        package_id: str = "default",
    ) -> Checkpoint | None:
        """Return one package checkpoint from the exact approved run scope."""

        scope = self._scope_key(run_id=run_id, contract_hash=contract_hash)
        return self._best_known_by_scope.get(scope, {}).get(package_id)

    def best_known_by_package(
        self, *, run_id: str, contract_hash: str
    ) -> Mapping[str, Checkpoint]:
        """Expose an immutable package view for one exact approved run scope."""

        scope = self._scope_key(run_id=run_id, contract_hash=contract_hash)
        return MappingProxyType(self._best_known_by_scope.get(scope, {}))

    def consider(
        self,
        manifest: EvidenceManifest,
        *,
        required_criteria: frozenset[str],
        run_id: str,
        contract_hash: str,
        package_id: str = "default",
    ) -> CheckpointDecision:
        if not package_id.strip():
            raise ValueError("package_id must not be empty")
        scope = self._scope_key(run_id=run_id, contract_hash=contract_hash)
        scoped_checkpoints = self._best_known_by_scope.setdefault(scope, {})
        previous = scoped_checkpoints.get(package_id)
        relevant_records = tuple(
            record
            for record in manifest.records
            if record.criterion_id in required_criteria
        )
        records_by_criterion = {
            criterion_id: tuple(
                record
                for record in relevant_records
                if record.criterion_id == criterion_id
            )
            for criterion_id in required_criteria
        }
        failed = sorted(
            criterion_id
            for criterion_id in required_criteria
            if manifest.status_for(criterion_id) is EvidenceStatus.FAIL
        )
        if failed:
            # Hard failures are authoritative for the current revision and
            # criterion, regardless of which repair package detected them.
            # Other positive records in this rejected candidate stay ineligible.
            current = self._evidence_by_scope_revision.setdefault(
                (*scope, manifest.input_revision), {}
            )
            for criterion_id in failed:
                current[criterion_id] = records_by_criterion[criterion_id]
            return CheckpointDecision(
                False,
                f"hard failure: {', '.join(failed)}",
                previous,
            )

        passed = manifest.passed()
        if (
            previous
            and previous.input_revision != manifest.input_revision
            and not previous.accepted_criteria.issubset(passed)
        ):
            lost = sorted(previous.accepted_criteria - passed)
            return CheckpointDecision(
                False,
                f"candidate regresses best-known criteria: {', '.join(lost)}",
                previous,
            )
        missing = sorted(required_criteria - passed)
        if missing:
            return CheckpointDecision(
                False,
                f"pending evidence: {', '.join(missing)}",
                previous,
            )

        checkpoint = Checkpoint(
            run_id=run_id,
            contract_hash=contract_hash,
            package_id=package_id,
            input_revision=manifest.input_revision,
            accepted_criteria=required_criteria,
            evidence_count=len(manifest.records),
        )
        scoped_checkpoints[package_id] = checkpoint
        current = self._evidence_by_scope_revision.setdefault(
            (*scope, manifest.input_revision), {}
        )
        for criterion_id in required_criteria:
            current[criterion_id] = records_by_criterion[criterion_id]
        return CheckpointDecision(True, "all required current evidence passed", checkpoint)

    def current_acceptance(
        self,
        criterion_ids: frozenset[str],
        *,
        run_id: str,
        contract_hash: str,
        input_revision: str,
    ) -> dict[str, EvidenceStatus]:
        """Return eligible evidence for one run, contract, and revision."""

        scope = self._scope_key(run_id=run_id, contract_hash=contract_hash)
        aggregate = EvidenceManifest(input_revision)
        for records in self._evidence_by_scope_revision.get(
            (*scope, input_revision), {}
        ).values():
            aggregate.records.extend(records)
        return {
            criterion_id: aggregate.status_for(criterion_id)
            for criterion_id in criterion_ids
        }
