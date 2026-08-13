"""Objective progress signals; activity alone is deliberately not progress."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProgressDelta:
    completed_packages: int = 0
    changed_criteria: int = 0
    new_evidence: int = 0
    changed_artifacts: int = 0
    new_blockers: int = 0

    @property
    def is_progress(self) -> bool:
        return any(
            value > 0
            for value in (
                self.completed_packages,
                self.changed_criteria,
                self.new_evidence,
                self.changed_artifacts,
                self.new_blockers,
            )
        )


NO_PROGRESS = ProgressDelta()
