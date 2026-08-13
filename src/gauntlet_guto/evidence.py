"""Fresh, artifact-backed evidence evaluated before model judgment."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Iterable

from .packages import WorkPackage


class Producer(StrEnum):
    COMMAND = "command"
    QUERY = "query"
    ARTIFACT = "artifact"
    BROWSER = "browser"
    CRITIC = "critic"


class EvidenceStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    PENDING = "PENDING"


DETERMINISTIC_PRODUCERS = {
    Producer.COMMAND,
    Producer.QUERY,
    Producer.ARTIFACT,
    Producer.BROWSER,
}


@dataclass(frozen=True, slots=True)
class EvidenceRecord:
    criterion_id: str
    producer: Producer
    invocation: str
    status: EvidenceStatus
    artifact_ref: str
    observed_at: str
    input_revision: str
    hard: bool = True

    def __post_init__(self) -> None:
        for name in (
            "criterion_id",
            "invocation",
            "artifact_ref",
            "observed_at",
            "input_revision",
        ):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be empty")
        if self.producer is Producer.CRITIC and self.hard:
            raise ValueError("critic judgment cannot be hard evidence")


@dataclass(slots=True)
class EvidenceManifest:
    input_revision: str
    records: list[EvidenceRecord] = field(default_factory=list)

    def add(self, record: EvidenceRecord) -> None:
        if record.input_revision != self.input_revision:
            raise ValueError("evidence input revision does not match the manifest")
        self.records.append(record)

    def records_for(self, criterion_id: str) -> tuple[EvidenceRecord, ...]:
        return tuple(item for item in self.records if item.criterion_id == criterion_id)

    def status_for(self, criterion_id: str) -> EvidenceStatus:
        records = self.records_for(criterion_id)
        hard = [item for item in records if item.hard]
        if any(item.status is EvidenceStatus.FAIL for item in hard):
            return EvidenceStatus.FAIL
        if hard and all(item.status is EvidenceStatus.PASS for item in hard):
            return EvidenceStatus.PASS
        soft = [item for item in records if not item.hard]
        if soft and all(item.status is EvidenceStatus.PASS for item in soft):
            return EvidenceStatus.PASS
        return EvidenceStatus.PENDING

    def passed(self) -> frozenset[str]:
        criterion_ids = {item.criterion_id for item in self.records}
        return frozenset(
            criterion_id
            for criterion_id in criterion_ids
            if self.status_for(criterion_id) is EvidenceStatus.PASS
        )

    def repair_packages(self) -> tuple[WorkPackage, ...]:
        failures = sorted(
            {
                item.criterion_id
                for item in self.records
                if item.hard and item.status is EvidenceStatus.FAIL
            }
        )
        return tuple(
            WorkPackage(
                id=f"repair-{criterion_id}",
                goal=f"repair hard failure for {criterion_id}",
                acceptance_ids=(criterion_id,),
                hard_gap=True,
            )
            for criterion_id in failures
        )


def verification_order(producers: Iterable[Producer]) -> tuple[Producer, ...]:
    """Put concrete checks before the conditional critic tier."""

    rank = {
        Producer.COMMAND: 0,
        Producer.QUERY: 1,
        Producer.ARTIFACT: 2,
        Producer.BROWSER: 3,
        Producer.CRITIC: 4,
    }
    return tuple(sorted(producers, key=rank.__getitem__))
