"""Runtime-neutral contracts for the three-cycle Gauntlet pipeline.

The module deliberately models artifacts and transition policy only.  It does
does not execute external workers or prescribe a fixed
number of review rounds.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
import hashlib
import json
import re
from typing import Any

from .contracts import canonical_json, validate_identifier


_HASH_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_META_REQUIRED_SKILLS = frozenset(("context-engineering", "idea-refine"))
_META_CLARIFICATION_SKILLS = frozenset(("interview-me", "clarification-plan"))
_BLOCKING_SEVERITIES = frozenset(
    ("CRITICAL", "BLOCKING", "HIGH", "REQUIRED")
)


class PipelineError(ValueError):
    """Raised when a pipeline artifact cannot safely advance."""


class PipelineHashMismatchError(PipelineError):
    """Raised when persisted artifact content does not match its hash."""


class ArtifactStatus(StrEnum):
    DRAFT = "DRAFT"
    READY = "READY"


class ReviewVerdict(StrEnum):
    PASS = "PASS"
    FIX = "FIX"
    ABSTAIN = "ABSTAIN"


class FindingSeverity(StrEnum):
    CRITICAL = "CRITICAL"
    BLOCKING = "BLOCKING"
    HIGH = "HIGH"
    REQUIRED = "REQUIRED"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    OPTIONAL = "OPTIONAL"
    NIT = "NIT"
    FYI = "FYI"


class FindingDisposition(StrEnum):
    REPAIR_REVERIFY = "TARGETED_REPAIR_REVERIFY"
    BACKLOG = "AUTOMATIC_BACKLOG"


class ExecutionAction(StrEnum):
    TARGETED_REPAIR_REVERIFY = "TARGETED_REPAIR_REVERIFY"
    VERIFY_REMAINING = "VERIFY_REMAINING"
    COMPLETE = "COMPLETE"


class GraphNode(StrEnum):
    """Executable Cycle 3 nodes exposed to the root orchestrator."""

    BUILD = "guto-build"
    VERIFY = "guto-verify"
    REVIEW = "guto-review"
    COMPLETE = "complete"


def _text(value: str, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise PipelineError(f"{field_name} must be a non-empty string")
    return value


def _items(
    values: Sequence[str], *, field_name: str, required: bool = False
) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise PipelineError(f"{field_name} must be a sequence of strings")
    normalized = tuple(
        sorted({_text(item, field_name=f"{field_name}[]") for item in values})
    )
    if required and not normalized:
        raise PipelineError(f"{field_name} must not be empty")
    return normalized


def _ordered_unique(
    values: Sequence[str], *, field_name: str, required: bool = False
) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise PipelineError(f"{field_name} must be a sequence of strings")
    normalized: list[str] = []
    seen: set[str] = set()
    for item in values:
        value = _text(item, field_name=f"{field_name}[]")
        if value in seen:
            raise PipelineError(f"{field_name} must contain unique values")
        seen.add(value)
        normalized.append(value)
    if required and not normalized:
        raise PipelineError(f"{field_name} must not be empty")
    return tuple(normalized)


def _hash(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def _verify_hash(value: str, *, field_name: str) -> str:
    if not isinstance(value, str) or not _HASH_PATTERN.fullmatch(value):
        raise PipelineError(f"{field_name} must be a lowercase SHA-256 hash")
    return value


@dataclass(frozen=True, slots=True)
class SkillReceipt:
    """Durable proof that one named skill produced an artifact."""

    skill: str
    artifact_ref: str

    def __post_init__(self) -> None:
        _text(self.skill, field_name="skill_receipt.skill")
        _text(self.artifact_ref, field_name="skill_receipt.artifact_ref")

    def to_dict(self) -> dict[str, str]:
        return {"skill": self.skill, "artifact_ref": self.artifact_ref}

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> SkillReceipt:
        return cls(skill=value["skill"], artifact_ref=value["artifact_ref"])


@dataclass(frozen=True, slots=True)
class ReviewReceipt:
    """Evidence for the single final plan review by a fresh identity."""

    reviewer_id: str
    producer_id: str
    verdict: ReviewVerdict
    artifact_ref: str

    def __post_init__(self) -> None:
        for name in ("reviewer_id", "producer_id", "artifact_ref"):
            _text(getattr(self, name), field_name=f"review_receipt.{name}")
        if self.reviewer_id == self.producer_id:
            raise PipelineError("final plan review must be independent of its producer")
        if not isinstance(self.verdict, ReviewVerdict):
            object.__setattr__(self, "verdict", ReviewVerdict(self.verdict))

    def to_dict(self) -> dict[str, str]:
        return {
            "reviewer_id": self.reviewer_id,
            "producer_id": self.producer_id,
            "verdict": self.verdict.value,
            "artifact_ref": self.artifact_ref,
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> ReviewReceipt:
        return cls(
            reviewer_id=value["reviewer_id"],
            producer_id=value["producer_id"],
            verdict=ReviewVerdict(value["verdict"]),
            artifact_ref=value["artifact_ref"],
        )


@dataclass(frozen=True, slots=True)
class Finding:
    """One evidence-bound execution or plan finding."""

    id: str
    criterion_id: str
    severity: FindingSeverity
    summary: str
    evidence_refs: tuple[str, ...]
    target_refs: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        validate_identifier(self.id, field_name="finding.id")
        validate_identifier(self.criterion_id, field_name="finding.criterion_id")
        _text(self.summary, field_name="finding.summary")
        if not isinstance(self.severity, FindingSeverity):
            object.__setattr__(self, "severity", FindingSeverity(self.severity))
        object.__setattr__(
            self,
            "evidence_refs",
            _items(self.evidence_refs, field_name="finding.evidence_refs", required=True),
        )
        object.__setattr__(
            self,
            "target_refs",
            _items(self.target_refs, field_name="finding.target_refs"),
        )
        if self.is_blocking and not self.target_refs:
            raise PipelineError("blocking finding requires target_refs for targeted repair")

    @property
    def is_blocking(self) -> bool:
        return self.severity.value in _BLOCKING_SEVERITIES

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "criterion_id": self.criterion_id,
            "severity": self.severity.value,
            "summary": self.summary,
            "evidence_refs": list(self.evidence_refs),
            "target_refs": list(self.target_refs),
        }

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> Finding:
        return cls(
            id=value["id"],
            criterion_id=value["criterion_id"],
            severity=FindingSeverity(value["severity"]),
            summary=value["summary"],
            evidence_refs=tuple(value["evidence_refs"]),
            target_refs=tuple(value.get("target_refs", ())),
        )


def _normalize_receipts(
    receipts: Sequence[SkillReceipt], *, field_name: str
) -> tuple[SkillReceipt, ...]:
    values = tuple(receipts)
    if not all(isinstance(item, SkillReceipt) for item in values):
        raise PipelineError(f"{field_name} must contain SkillReceipt values")
    by_skill: dict[str, SkillReceipt] = {}
    for receipt in values:
        if receipt.skill in by_skill:
            raise PipelineError(f"{field_name} contains duplicate skill {receipt.skill!r}")
        by_skill[receipt.skill] = receipt
    return tuple(by_skill[key] for key in sorted(by_skill))


@dataclass(frozen=True, slots=True)
class MetaPromptArtifact:
    """Cycle 1 output: a refined prompt anchored to the real success bar."""

    goal: str
    real_bar: str
    rules: tuple[str, ...]
    boundaries: tuple[str, ...]
    accepted_amendments: tuple[str, ...]
    exploration_refs: tuple[str, ...]
    skill_receipts: tuple[SkillReceipt, ...]
    prompt_text: str
    material_open_decisions: tuple[str, ...] = ()
    status: ArtifactStatus = ArtifactStatus.DRAFT
    metaprompt_hash: str = field(init=False)

    def __post_init__(self) -> None:
        for name in ("goal", "real_bar", "prompt_text"):
            _text(getattr(self, name), field_name=f"metaprompt.{name}")
        for name, required in (
            ("rules", True),
            ("boundaries", True),
            ("accepted_amendments", False),
            ("exploration_refs", True),
            ("material_open_decisions", False),
        ):
            object.__setattr__(
                self,
                name,
                _items(getattr(self, name), field_name=f"metaprompt.{name}", required=required),
            )
        object.__setattr__(
            self,
            "skill_receipts",
            _normalize_receipts(self.skill_receipts, field_name="metaprompt.skill_receipts"),
        )
        if not isinstance(self.status, ArtifactStatus):
            object.__setattr__(self, "status", ArtifactStatus(self.status))
        if self.status is ArtifactStatus.READY:
            self._validate_readiness()
        object.__setattr__(self, "metaprompt_hash", _hash(self._payload()))

    def _validate_readiness(self) -> None:
        skills = {receipt.skill for receipt in self.skill_receipts}
        missing = sorted(_META_REQUIRED_SKILLS - skills)
        if missing:
            raise PipelineError("READY metaprompt is missing skill receipts: " + ", ".join(missing))
        if not skills.intersection(_META_CLARIFICATION_SKILLS):
            raise PipelineError(
                "READY metaprompt requires an interview-me or clarification-plan receipt"
            )
        if self.material_open_decisions:
            raise PipelineError("READY metaprompt cannot contain material_open_decisions")

    @property
    def is_ready(self) -> bool:
        return self.status is ArtifactStatus.READY

    def _payload(self) -> dict[str, Any]:
        return {
            "artifact_type": "metaprompt",
            "goal": self.goal,
            "real_bar": self.real_bar,
            "rules": list(self.rules),
            "boundaries": list(self.boundaries),
            "accepted_amendments": list(self.accepted_amendments),
            "exploration_refs": list(self.exploration_refs),
            "skill_receipts": [item.to_dict() for item in self.skill_receipts],
            "prompt_text": self.prompt_text,
            "material_open_decisions": list(self.material_open_decisions),
            "status": self.status.value,
        }

    def to_dict(self) -> dict[str, Any]:
        return {**self._payload(), "metaprompt_hash": self.metaprompt_hash}

    def canonical_json(self) -> str:
        return canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> MetaPromptArtifact:
        artifact = cls(
            goal=value["goal"],
            real_bar=value["real_bar"],
            rules=tuple(value["rules"]),
            boundaries=tuple(value["boundaries"]),
            accepted_amendments=tuple(value.get("accepted_amendments", ())),
            exploration_refs=tuple(value["exploration_refs"]),
            skill_receipts=tuple(
                SkillReceipt.from_dict(item) for item in value["skill_receipts"]
            ),
            prompt_text=value["prompt_text"],
            material_open_decisions=tuple(value.get("material_open_decisions", ())),
            status=ArtifactStatus(value["status"]),
        )
        recorded = value.get("metaprompt_hash")
        if recorded is not None and recorded != artifact.metaprompt_hash:
            raise PipelineHashMismatchError("metaprompt_hash does not match artifact content")
        return artifact

    @classmethod
    def from_json(cls, value: str) -> MetaPromptArtifact:
        parsed = json.loads(value)
        if not isinstance(parsed, Mapping):
            raise PipelineError("metaprompt JSON must contain an object")
        return cls.from_dict(parsed)


@dataclass(frozen=True, slots=True)
class PlanArtifact:
    """Cycle 2 output: one reviewed executable plan bound to Cycle 1."""

    metaprompt_hash: str
    clarification_receipts: tuple[SkillReceipt, ...]
    planning_receipt: SkillReceipt
    plan_text: str
    task_ids: tuple[str, ...]
    final_review_receipts: tuple[ReviewReceipt, ...]
    blocking_findings: tuple[Finding, ...] = ()
    status: ArtifactStatus = ArtifactStatus.DRAFT
    plan_hash: str = field(init=False)

    def __post_init__(self) -> None:
        _verify_hash(self.metaprompt_hash, field_name="plan.metaprompt_hash")
        _text(self.plan_text, field_name="plan.plan_text")
        object.__setattr__(
            self,
            "task_ids",
            _ordered_unique(self.task_ids, field_name="plan.task_ids", required=True),
        )
        for task_id in self.task_ids:
            validate_identifier(task_id, field_name="plan.task_ids[]")
        object.__setattr__(
            self,
            "clarification_receipts",
            _normalize_receipts(
                self.clarification_receipts,
                field_name="plan.clarification_receipts",
            ),
        )
        if not isinstance(self.planning_receipt, SkillReceipt):
            raise PipelineError("plan.planning_receipt must be a SkillReceipt")
        reviews = tuple(self.final_review_receipts)
        if not all(isinstance(item, ReviewReceipt) for item in reviews):
            raise PipelineError("plan.final_review_receipts must contain ReviewReceipt values")
        if len(reviews) > 1:
            raise PipelineError("plan.final_review_receipts permits at most one final review")
        object.__setattr__(self, "final_review_receipts", reviews)
        findings = tuple(self.blocking_findings)
        if not all(isinstance(item, Finding) for item in findings):
            raise PipelineError("plan.blocking_findings must contain Finding values")
        if any(not item.is_blocking for item in findings):
            raise PipelineError("plan.blocking_findings may contain only blocking severities")
        object.__setattr__(self, "blocking_findings", findings)
        if not isinstance(self.status, ArtifactStatus):
            object.__setattr__(self, "status", ArtifactStatus(self.status))
        if self.status is ArtifactStatus.READY:
            self._validate_readiness()
        object.__setattr__(self, "plan_hash", _hash(self._payload()))

    def _validate_readiness(self) -> None:
        clarification_skills = {item.skill for item in self.clarification_receipts}
        if "clarification-plan" not in clarification_skills:
            raise PipelineError("READY plan requires a clarification-plan receipt")
        if self.planning_receipt.skill != "planning-and-task-breakdown":
            raise PipelineError("READY plan requires a planning-and-task-breakdown receipt")
        if len(self.final_review_receipts) != 1:
            raise PipelineError("READY plan requires exactly one independent final review receipt")
        if self.final_review_receipts[0].verdict is not ReviewVerdict.PASS:
            raise PipelineError("READY plan requires a passing final review")
        if self.blocking_findings:
            raise PipelineError("READY plan requires zero blocking findings")

    @property
    def is_execution_ready(self) -> bool:
        return self.status is ArtifactStatus.READY

    def _payload(self) -> dict[str, Any]:
        return {
            "artifact_type": "plan",
            "metaprompt_hash": self.metaprompt_hash,
            "clarification_receipts": [
                item.to_dict() for item in self.clarification_receipts
            ],
            "planning_receipt": self.planning_receipt.to_dict(),
            "plan_text": self.plan_text,
            "task_ids": list(self.task_ids),
            "final_review_receipts": [
                item.to_dict() for item in self.final_review_receipts
            ],
            "blocking_findings": [item.to_dict() for item in self.blocking_findings],
            "status": self.status.value,
        }

    def to_dict(self) -> dict[str, Any]:
        return {**self._payload(), "plan_hash": self.plan_hash}

    def canonical_json(self) -> str:
        return canonical_json(self.to_dict())

    @classmethod
    def from_dict(cls, value: Mapping[str, Any]) -> PlanArtifact:
        artifact = cls(
            metaprompt_hash=value["metaprompt_hash"],
            clarification_receipts=tuple(
                SkillReceipt.from_dict(item)
                for item in value["clarification_receipts"]
            ),
            planning_receipt=SkillReceipt.from_dict(value["planning_receipt"]),
            plan_text=value["plan_text"],
            task_ids=tuple(value["task_ids"]),
            final_review_receipts=tuple(
                ReviewReceipt.from_dict(item)
                for item in value["final_review_receipts"]
            ),
            blocking_findings=tuple(
                Finding.from_dict(item) for item in value.get("blocking_findings", ())
            ),
            status=ArtifactStatus(value["status"]),
        )
        recorded = value.get("plan_hash")
        if recorded is not None and recorded != artifact.plan_hash:
            raise PipelineHashMismatchError("plan_hash does not match artifact content")
        return artifact

    @classmethod
    def from_json(cls, value: str) -> PlanArtifact:
        parsed = json.loads(value)
        if not isinstance(parsed, Mapping):
            raise PipelineError("plan JSON must contain an object")
        return cls.from_dict(parsed)


@dataclass(frozen=True, slots=True)
class CriterionResult:
    criterion_id: str
    passed: bool

    def __post_init__(self) -> None:
        validate_identifier(self.criterion_id, field_name="criterion_result.criterion_id")
        if not isinstance(self.passed, bool):
            raise PipelineError("criterion_result.passed must be boolean")


@dataclass(frozen=True, slots=True)
class FindingDecision:
    finding_id: str
    disposition: FindingDisposition
    target_refs: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class BacklogEntry:
    finding_id: str
    criterion_id: str
    severity: FindingSeverity
    summary: str
    evidence_refs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ExecutionDecision:
    action: ExecutionAction
    dispositions: tuple[FindingDecision, ...]
    backlog: tuple[BacklogEntry, ...]
    failed_criterion_ids: tuple[str, ...]

    @property
    def is_complete(self) -> bool:
        return self.action is ExecutionAction.COMPLETE


class ExecutionPolicy:
    """Cycle 3 severity routing and evidence-based convergence policy."""

    def evaluate(
        self,
        *,
        criterion_results: Sequence[CriterionResult],
        findings: Sequence[Finding],
    ) -> ExecutionDecision:
        results = tuple(criterion_results)
        if not results:
            raise PipelineError("criterion_results must not be empty")
        if not all(isinstance(item, CriterionResult) for item in results):
            raise PipelineError("criterion_results must contain CriterionResult values")
        criterion_ids = tuple(item.criterion_id for item in results)
        if len(set(criterion_ids)) != len(criterion_ids):
            raise PipelineError("criterion_results ids must be unique")

        finding_values = tuple(findings)
        if not all(isinstance(item, Finding) for item in finding_values):
            raise PipelineError("findings must contain Finding values")
        unknown = sorted(
            {item.criterion_id for item in finding_values} - set(criterion_ids)
        )
        if unknown:
            raise PipelineError(
                "findings reference unknown criteria: " + ", ".join(unknown)
            )

        dispositions: list[FindingDecision] = []
        backlog: list[BacklogEntry] = []
        blockers: list[Finding] = []
        for finding in sorted(finding_values, key=lambda item: item.id):
            if finding.is_blocking:
                blockers.append(finding)
                dispositions.append(
                    FindingDecision(
                        finding_id=finding.id,
                        disposition=FindingDisposition.REPAIR_REVERIFY,
                        target_refs=finding.target_refs,
                    )
                )
            else:
                dispositions.append(
                    FindingDecision(
                        finding_id=finding.id,
                        disposition=FindingDisposition.BACKLOG,
                    )
                )
                backlog.append(
                    BacklogEntry(
                        finding_id=finding.id,
                        criterion_id=finding.criterion_id,
                        severity=finding.severity,
                        summary=finding.summary,
                        evidence_refs=finding.evidence_refs,
                    )
                )

        failed = tuple(sorted(item.criterion_id for item in results if not item.passed))
        if blockers:
            action = ExecutionAction.TARGETED_REPAIR_REVERIFY
        elif failed:
            action = ExecutionAction.VERIFY_REMAINING
        else:
            action = ExecutionAction.COMPLETE
        return ExecutionDecision(
            action=action,
            dispositions=tuple(dispositions),
            backlog=tuple(backlog),
            failed_criterion_ids=failed,
        )


@dataclass(frozen=True, slots=True)
class GraphTransition:
    """The next real skill edge and the evidence that selected it."""

    node: GraphNode
    backlog: tuple[BacklogEntry, ...] = ()
    target_refs: tuple[str, ...] = ()


class ExecutionGraphRouter:
    """Route the automatic Build → Verify → Review convergence loop.

    This object selects edges; the Codex root invokes the named skill.  It has
    no review-round counter: evidence and blocking severity decide convergence.
    """

    def __init__(self, policy: ExecutionPolicy | None = None) -> None:
        self.policy = policy or ExecutionPolicy()

    def start(self) -> GraphTransition:
        return GraphTransition(GraphNode.BUILD)

    def after_build(self) -> GraphTransition:
        return GraphTransition(GraphNode.VERIFY)

    def after_verify(self) -> GraphTransition:
        return GraphTransition(GraphNode.REVIEW)

    def after_review(
        self,
        *,
        criterion_results: Sequence[CriterionResult],
        findings: Sequence[Finding],
    ) -> GraphTransition:
        decision = self.policy.evaluate(
            criterion_results=criterion_results,
            findings=findings,
        )
        if decision.action is ExecutionAction.TARGETED_REPAIR_REVERIFY:
            targets = tuple(
                sorted(
                    {
                        target
                        for disposition in decision.dispositions
                        if disposition.disposition
                        is FindingDisposition.REPAIR_REVERIFY
                        for target in disposition.target_refs
                    }
                )
            )
            return GraphTransition(
                node=GraphNode.BUILD,
                backlog=decision.backlog,
                target_refs=targets,
            )
        if decision.action is ExecutionAction.VERIFY_REMAINING:
            return GraphTransition(
                node=GraphNode.VERIFY,
                backlog=decision.backlog,
                target_refs=decision.failed_criterion_ids,
            )
        return GraphTransition(
            node=GraphNode.COMPLETE,
            backlog=decision.backlog,
        )
