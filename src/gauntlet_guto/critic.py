"""Conditional blind-critic policy with deduplication and hard-evidence precedence."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
import hashlib
import json

from .agents.capsule import AgentCapsule
from .agents.registry import AgentRegistry, DispatchAction
from .agents.roles import AgentRole


class HardEvidenceOverrideError(ValueError):
    pass


class CriticTrigger(StrEnum):
    JUDGMENT = "judgment"
    MATERIAL_RISK = "material_risk"
    CONFLICTING_EVIDENCE = "conflicting_evidence"
    PERSISTENT_HARD_FAILURE = "persistent_hard_failure"
    EXPLICIT_REQUIRED = "critic_required"


class CriticVerdict(StrEnum):
    PASS = "PASS"
    FIX = "FIX"
    ABSTAIN = "ABSTAIN"


def _text(value: str, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must not be empty")
    return value


def _items(
    values: tuple[str, ...], *, field_name: str, required: bool = False
) -> tuple[str, ...]:
    normalized = tuple(
        sorted({_text(value, field_name=f"{field_name}[]") for value in values})
    )
    if required and not normalized:
        raise ValueError(f"{field_name} must not be empty")
    return normalized


@dataclass(frozen=True, slots=True)
class CriticFinding:
    id: str
    criterion_id: str
    summary: str
    evidence_refs: tuple[str, ...]

    def __post_init__(self) -> None:
        for field_name in ("id", "criterion_id", "summary"):
            _text(getattr(self, field_name), field_name=field_name)
        object.__setattr__(
            self,
            "evidence_refs",
            _items(self.evidence_refs, field_name="evidence_refs", required=True),
        )


@dataclass(frozen=True, slots=True)
class CriticResult:
    verdict: CriticVerdict
    findings: tuple[CriticFinding, ...] = ()
    abstain_reason: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.verdict, CriticVerdict):
            object.__setattr__(self, "verdict", CriticVerdict(self.verdict))
        findings = tuple(self.findings)
        if not all(isinstance(finding, CriticFinding) for finding in findings):
            raise ValueError("findings must contain CriticFinding values")
        object.__setattr__(self, "findings", findings)
        if self.verdict is CriticVerdict.FIX and not findings:
            raise ValueError("FIX requires at least one finding")
        if self.verdict is not CriticVerdict.FIX and findings:
            raise ValueError(f"{self.verdict.value} must not contain findings")
        if self.verdict is CriticVerdict.ABSTAIN:
            if self.abstain_reason is None or not self.abstain_reason.strip():
                raise ValueError("ABSTAIN requires abstain_reason")
        elif self.abstain_reason is not None:
            raise ValueError(f"{self.verdict.value} must not contain abstain_reason")


@dataclass(frozen=True, slots=True)
class CriticRequest:
    run_id: str
    session_id: str
    scope_key: str
    objective_key: str
    rubric_key: str
    criterion_ids: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    input_revision: str
    triggers: tuple[CriticTrigger, ...]
    finding_set: tuple[str, ...]
    hard_failure_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for field_name in (
            "run_id",
            "session_id",
            "scope_key",
            "objective_key",
            "rubric_key",
            "input_revision",
        ):
            _text(getattr(self, field_name), field_name=field_name)
        for field_name, required in (
            ("criterion_ids", True),
            ("evidence_refs", True),
            ("finding_set", True),
            ("hard_failure_ids", False),
        ):
            object.__setattr__(
                self,
                field_name,
                _items(getattr(self, field_name), field_name=field_name, required=required),
            )
        triggers = tuple(
            sorted({CriticTrigger(trigger) for trigger in self.triggers}, key=lambda item: item.value)
        )
        object.__setattr__(self, "triggers", triggers)
        unknown_failures = set(self.hard_failure_ids) - set(self.criterion_ids)
        if unknown_failures:
            raise ValueError(
                "hard_failure_ids must be a subset of criterion_ids: "
                + ", ".join(sorted(unknown_failures))
            )

    def fingerprint(self) -> str:
        payload = {
            "run_id": self.run_id,
            "session_id": self.session_id,
            "scope_key": self.scope_key,
            "objective_key": self.objective_key,
            "rubric_key": self.rubric_key,
            "criterion_ids": self.criterion_ids,
            "evidence_refs": self.evidence_refs,
            "input_revision": self.input_revision,
            "triggers": tuple(trigger.value for trigger in self.triggers),
            "finding_set": self.finding_set,
            "hard_failure_ids": self.hard_failure_ids,
        }
        encoded = json.dumps(
            payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def capsule(self) -> AgentCapsule:
        return AgentCapsule(
            run_id=self.run_id,
            session_id=self.session_id,
            role=AgentRole.CRITIC,
            scope_key=self.scope_key,
            objective_key=self.objective_key,
            rubric_key=self.rubric_key,
            finding_set=self.finding_set,
            ownership=(),
            criterion_ids=self.criterion_ids,
            artifact_refs=self.evidence_refs,
            return_schema=("verdict", "findings", "abstain_reason", "evidence_refs"),
        )


@dataclass(frozen=True, slots=True)
class CriticDecision:
    action: DispatchAction
    agent_id: str | None
    capsule: AgentCapsule | None
    reason: str
    input_fingerprint: str


class CriticCoordinator:
    def __init__(self, registry: AgentRegistry) -> None:
        self._registry = registry
        self._pending_inputs: set[str] = set()
        self._assessed_inputs: set[str] = set()

    def plan(self, request: CriticRequest) -> CriticDecision:
        fingerprint = request.fingerprint()
        if not request.triggers:
            return CriticDecision(
                DispatchAction.DIRECT,
                None,
                None,
                "skip: deterministic evidence is green and no material trigger exists",
                fingerprint,
            )
        if fingerprint in self._pending_inputs or fingerprint in self._assessed_inputs:
            return CriticDecision(
                DispatchAction.DIRECT,
                None,
                None,
                "skip: identical critic input is pending or was already assessed",
                fingerprint,
            )

        capsule = request.capsule()
        dispatch = self._registry.dispatch(capsule, specialist_required=True)
        self._pending_inputs.add(fingerprint)
        return CriticDecision(
            dispatch.action,
            dispatch.agent_id,
            capsule,
            dispatch.reason,
            fingerprint,
        )

    def record_result(
        self, request: CriticRequest, result: CriticResult
    ) -> CriticResult:
        if request.hard_failure_ids and result.verdict is CriticVerdict.PASS:
            raise HardEvidenceOverrideError(
                "critic PASS cannot override current hard failure evidence"
            )
        for finding in result.findings:
            if finding.criterion_id not in request.criterion_ids:
                raise ValueError(
                    f"finding criterion {finding.criterion_id!r} is outside the critic rubric"
                )
            unknown_refs = set(finding.evidence_refs) - set(request.evidence_refs)
            if unknown_refs:
                raise ValueError(
                    "finding references evidence outside the blind capsule: "
                    + ", ".join(sorted(unknown_refs))
                )
        fingerprint = request.fingerprint()
        self._pending_inputs.discard(fingerprint)
        self._assessed_inputs.add(fingerprint)
        return result


__all__ = [
    "CriticCoordinator",
    "CriticDecision",
    "CriticFinding",
    "CriticRequest",
    "CriticResult",
    "CriticTrigger",
    "CriticVerdict",
    "HardEvidenceOverrideError",
]
