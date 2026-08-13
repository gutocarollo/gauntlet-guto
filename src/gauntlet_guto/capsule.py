"""Deterministic compact context that is safe to rehydrate by exact binding."""

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from .binding import RunBinding, matches
from .contracts import RunContract, RunState, canonical_json


TARGET_MIN_TOKENS = 1_500
TARGET_MAX_TOKENS = 3_000
MAX_CAPSULE_CHARS = TARGET_MAX_TOKENS * 4


@dataclass(frozen=True, slots=True)
class ContextCapsule:
    binding: RunBinding
    contract_hash: str
    contract_version: int
    objective: str
    status: str
    criteria: tuple[tuple[str, str], ...]
    decisions: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    gaps: tuple[str, ...]
    next_action: str
    artifact_refs: tuple[str, ...] = ()

    @classmethod
    def build(
        cls,
        binding: RunBinding,
        contract: RunContract,
        state: RunState,
        *,
        decisions: tuple[str, ...] = (),
        evidence_refs: tuple[str, ...] = (),
        gaps: tuple[str, ...] = (),
        next_action: str,
        artifact_refs: tuple[str, ...] = (),
    ) -> ContextCapsule:
        if (contract.run_id, contract.session_id) != (binding.run_id, binding.session_id):
            raise ValueError("contract does not match binding")
        if (state.run_id, state.session_id) != (binding.run_id, binding.session_id):
            raise ValueError("state does not match binding")
        return cls(
            binding=binding,
            contract_hash=contract.contract_hash,
            contract_version=contract.version,
            objective=contract.objective,
            status=state.status.value,
            criteria=tuple((item.id, item.statement) for item in contract.criteria),
            decisions=tuple(decisions),
            evidence_refs=tuple(evidence_refs),
            gaps=tuple(gaps),
            next_action=next_action,
            artifact_refs=tuple(artifact_refs),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "binding": self.binding.to_dict(),
            "contract_hash": self.contract_hash,
            "contract_version": self.contract_version,
            "objective": self.objective,
            "status": self.status,
            "criteria": [list(item) for item in self.criteria],
            "decisions": list(self.decisions),
            "evidence_refs": list(self.evidence_refs),
            "gaps": list(self.gaps),
            "next_action": self.next_action,
            "artifact_refs": list(self.artifact_refs),
        }

    def canonical_json(self) -> str:
        value = canonical_json(self.to_dict())
        if len(value) > MAX_CAPSULE_CHARS:
            raise ValueError(
                "capsule exceeds the 3,000-token target; move bulky content to artifact refs"
            )
        return value

    def render(self) -> str:
        lines = [
            f"# Gauntlet context: {self.binding.run_id}",
            f"repo: {self.binding.repository_identity}",
            f"session: {self.binding.session_id}",
            f"contract: v{self.contract_version} {self.contract_hash}",
            f"status: {self.status}",
            f"objective: {self.objective}",
            "criteria:",
            *(f"- {criterion_id}: {statement}" for criterion_id, statement in self.criteria),
            "decisions:",
            *(f"- {item}" for item in self.decisions),
            "evidence:",
            *(f"- {item}" for item in self.evidence_refs),
            "gaps:",
            *(f"- {item}" for item in self.gaps),
            "artifacts (read on demand):",
            *(f"- {item}" for item in self.artifact_refs),
            f"next action: {self.next_action}",
        ]
        rendered = "\n".join(lines) + "\n"
        if len(rendered) > MAX_CAPSULE_CHARS:
            raise ValueError(
                "capsule exceeds the 3,000-token target; move bulky content to artifact refs"
            )
        return rendered

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> ContextCapsule:
        binding = RunBinding(**value["binding"])
        return cls(
            binding=binding,
            contract_hash=value["contract_hash"],
            contract_version=value["contract_version"],
            objective=value["objective"],
            status=value["status"],
            criteria=tuple(tuple(item) for item in value["criteria"]),
            decisions=tuple(value["decisions"]),
            evidence_refs=tuple(value["evidence_refs"]),
            gaps=tuple(value["gaps"]),
            next_action=value["next_action"],
            artifact_refs=tuple(value.get("artifact_refs", ())),
        )


def compact(capsule: ContextCapsule, path: str | Path) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{destination.name}.", suffix=".tmp", dir=destination.parent
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(capsule.canonical_json() + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def hydrate(path: str | Path, expected: RunBinding) -> ContextCapsule | None:
    source = Path(path)
    if not source.is_file():
        return None
    value = json.loads(source.read_text())
    capsule = ContextCapsule.from_dict(value)
    return capsule if matches(expected, capsule.binding) else None
