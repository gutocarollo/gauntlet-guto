"""Read-only capability detection for the existing guto-* phase contracts."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


PHASES = ("guto-plan", "guto-build", "guto-verify", "guto-review")
SUPPORTING_CAPABILITIES = (
    "context-engineering",
    "idea-refine",
    "interview-me",
    "clarification-plan",
    "planning-and-task-breakdown",
    "repo-wiki-curator",
)
CAPABILITIES = PHASES + SUPPORTING_CAPABILITIES


@dataclass(frozen=True, slots=True)
class PhaseCapability:
    name: str
    path: Path | None

    @property
    def available(self) -> bool:
        return self.path is not None


class GutoAdapter:
    """Detect, route, and never modify external Guto Skills."""

    def __init__(self, capabilities: dict[str, PhaseCapability]) -> None:
        self.capabilities = dict(capabilities)

    @classmethod
    def discover(cls, roots: Iterable[str | Path]) -> GutoAdapter:
        candidates = tuple(Path(root) for root in roots)
        capabilities: dict[str, PhaseCapability] = {}
        for phase in CAPABILITIES:
            path = next(
                (
                    root / phase / "SKILL.md"
                    for root in candidates
                    if (root / phase / "SKILL.md").is_file()
                ),
                None,
            )
            capabilities[phase] = PhaseCapability(phase, path)
        return cls(capabilities)

    def capability(self, name: str) -> PhaseCapability:
        """Return one discovered skill without invoking or modifying it."""

        try:
            return self.capabilities[name]
        except KeyError as exc:
            raise ValueError(f"unknown Guto capability: {name}") from exc

    def phase_for(
        self,
        stage: str,
        *,
        low_risk: bool = False,
        hard_evidence_green: bool = False,
        judgment_required: bool = False,
    ) -> PhaseCapability | None:
        mapping = {
            "definition": "guto-plan",
            "work": "guto-build",
            "verify": "guto-verify",
            "review": "guto-review",
        }
        if stage not in mapping:
            raise ValueError(f"unknown phase stage: {stage}")
        if (
            stage == "review"
            and low_risk
            and hard_evidence_green
            and not judgment_required
        ):
            return None
        return self.capabilities[mapping[stage]]

    def execution_name(self, stage: str, **policy: bool) -> str | None:
        """Return external capability name or a provider-native semantic fallback."""

        capability = self.phase_for(stage, **policy)
        if capability is None:
            return None
        return capability.name if capability.available else f"native-{stage}"
