"""Exact repository/run/session identity for every durable artifact."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path

from .contracts import canonical_json, validate_identifier


@dataclass(frozen=True, slots=True)
class RunBinding:
    repository_identity: str
    run_id: str
    session_id: str

    def __post_init__(self) -> None:
        if not self.repository_identity.strip():
            raise ValueError("repository_identity must not be empty")
        validate_identifier(self.run_id, field_name="binding.run_id")
        validate_identifier(self.session_id, field_name="binding.session_id")

    def to_dict(self) -> dict[str, str]:
        return {
            "repository_identity": self.repository_identity,
            "run_id": self.run_id,
            "session_id": self.session_id,
        }

    @property
    def key(self) -> str:
        digest = hashlib.sha256(canonical_json(self.to_dict()).encode()).hexdigest()
        return digest[:24]

    def scoped_path(self, root: str | Path) -> Path:
        return Path(root) / self.key


def matches(expected: RunBinding, observed: RunBinding) -> bool:
    """Return true only for an exact three-part identity match."""

    return expected == observed
