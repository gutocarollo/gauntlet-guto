from __future__ import annotations

import pytest

from gauntlet_guto.pipeline import (
    ArtifactStatus,
    CriterionResult,
    ExecutionAction,
    ExecutionPolicy,
    Finding,
    FindingDisposition,
    FindingSeverity,
    MetaPromptArtifact,
    PipelineError,
    PlanArtifact,
    ReviewReceipt,
    ReviewVerdict,
    SkillReceipt,
)


def _receipt(skill: str) -> SkillReceipt:
    return SkillReceipt(skill=skill, artifact_ref=f"artifacts/{skill}.md")


def _ready_metaprompt() -> MetaPromptArtifact:
    return MetaPromptArtifact(
        goal="Deliver the approved repository change",
        real_bar="Every approved criterion has reproducible evidence",
        rules=("Preserve existing commits",),
        boundaries=("Do not call provider APIs",),
        accepted_amendments=("Backlog non-blocking findings",),
        exploration_refs=("artifacts/exploration/repository.md",),
        skill_receipts=(
            _receipt("context-engineering"),
            _receipt("idea-refine"),
            _receipt("clarification-plan"),
        ),
        prompt_text="Create an evidence-bound implementation plan.",
        status=ArtifactStatus.READY,
    )


def test_cycle_one_ready_requires_skill_chain_and_no_material_open_decisions() -> None:
    artifact = _ready_metaprompt()

    assert artifact.is_ready
    assert len(artifact.metaprompt_hash) == 64

    with pytest.raises(PipelineError, match="material_open_decisions"):
        MetaPromptArtifact(
            goal=artifact.goal,
            real_bar=artifact.real_bar,
            rules=artifact.rules,
            boundaries=artifact.boundaries,
            accepted_amendments=artifact.accepted_amendments,
            exploration_refs=artifact.exploration_refs,
            skill_receipts=artifact.skill_receipts,
            prompt_text=artifact.prompt_text,
            material_open_decisions=("Choose the deployment target",),
            status=ArtifactStatus.READY,
        )

    with pytest.raises(PipelineError, match="idea-refine"):
        MetaPromptArtifact(
            goal=artifact.goal,
            real_bar=artifact.real_bar,
            rules=artifact.rules,
            boundaries=artifact.boundaries,
            accepted_amendments=artifact.accepted_amendments,
            exploration_refs=artifact.exploration_refs,
            skill_receipts=(
                _receipt("context-engineering"),
                _receipt("interview-me"),
            ),
            prompt_text=artifact.prompt_text,
            status=ArtifactStatus.READY,
        )


def test_cycle_two_is_hash_bound_and_requires_exactly_one_independent_pass() -> None:
    metaprompt = _ready_metaprompt()
    review = ReviewReceipt(
        reviewer_id="reviewer-fresh-1",
        producer_id="planner-1",
        verdict=ReviewVerdict.PASS,
        artifact_ref="artifacts/reviews/final-plan.json",
    )
    plan = PlanArtifact(
        metaprompt_hash=metaprompt.metaprompt_hash,
        clarification_receipts=(_receipt("clarification-plan"),),
        planning_receipt=_receipt("planning-and-task-breakdown"),
        plan_text="T01 inspect; T02 implement; T03 verify.",
        task_ids=("T01", "T02", "T03"),
        final_review_receipts=(review,),
        blocking_findings=(),
        status=ArtifactStatus.READY,
    )

    assert plan.is_execution_ready
    assert len(plan.plan_hash) == 64
    assert plan.task_ids == ("T01", "T02", "T03")

    with pytest.raises(PipelineError, match="independent"):
        ReviewReceipt(
            reviewer_id="planner-1",
            producer_id="planner-1",
            verdict=ReviewVerdict.PASS,
            artifact_ref="artifacts/reviews/self-review.json",
        )

    with pytest.raises(PipelineError, match="exactly one"):
        PlanArtifact(
            metaprompt_hash=metaprompt.metaprompt_hash,
            clarification_receipts=(_receipt("clarification-plan"),),
            planning_receipt=_receipt("planning-and-task-breakdown"),
            plan_text="T01 inspect.",
            task_ids=("T01",),
            final_review_receipts=(),
            blocking_findings=(),
            status=ArtifactStatus.READY,
        )

    with pytest.raises(PipelineError, match="at most one"):
        PlanArtifact(
            metaprompt_hash=metaprompt.metaprompt_hash,
            clarification_receipts=(_receipt("clarification-plan"),),
            planning_receipt=_receipt("planning-and-task-breakdown"),
            plan_text="T02 follows T01.",
            task_ids=("T02", "T01"),
            final_review_receipts=(review, review),
            status=ArtifactStatus.DRAFT,
        )


def test_cycle_two_preserves_task_dependency_order() -> None:
    metaprompt = _ready_metaprompt()
    plan = PlanArtifact(
        metaprompt_hash=metaprompt.metaprompt_hash,
        clarification_receipts=(),
        planning_receipt=_receipt("planning-and-task-breakdown"),
        plan_text="Prepare before building, then verify.",
        task_ids=("T10-prepare", "T02-build", "T99-verify"),
        final_review_receipts=(),
    )

    assert plan.task_ids == ("T10-prepare", "T02-build", "T99-verify")


@pytest.mark.parametrize(
    "severity",
    (
        FindingSeverity.CRITICAL,
        FindingSeverity.BLOCKING,
        FindingSeverity.HIGH,
        FindingSeverity.REQUIRED,
    ),
)
def test_cycle_three_blocking_severities_trigger_targeted_repair_and_reverify(
    severity: FindingSeverity,
) -> None:
    finding = Finding(
        id=f"finding-{severity.value.lower()}",
        criterion_id="criterion-security",
        severity=severity,
        summary="The denied path is not proved.",
        evidence_refs=("artifacts/evidence/security.json",),
        target_refs=("src/auth.py", "tests/test_auth.py"),
    )

    decision = ExecutionPolicy().evaluate(
        criterion_results=(CriterionResult("criterion-security", passed=False),),
        findings=(finding,),
    )

    assert decision.action is ExecutionAction.TARGETED_REPAIR_REVERIFY
    assert decision.dispositions[0].disposition is FindingDisposition.REPAIR_REVERIFY
    assert decision.dispositions[0].target_refs == ("src/auth.py", "tests/test_auth.py")
    assert decision.backlog == ()


@pytest.mark.parametrize(
    "severity",
    (
        FindingSeverity.MEDIUM,
        FindingSeverity.LOW,
        FindingSeverity.OPTIONAL,
        FindingSeverity.NIT,
        FindingSeverity.FYI,
    ),
)
def test_cycle_three_non_blocking_findings_are_automatic_backlog(
    severity: FindingSeverity,
) -> None:
    finding = Finding(
        id=f"finding-{severity.value.lower()}",
        criterion_id="criterion-docs",
        severity=severity,
        summary="Documentation can be clearer.",
        evidence_refs=("docs/README.md",),
    )

    decision = ExecutionPolicy().evaluate(
        criterion_results=(CriterionResult("criterion-docs", passed=True),),
        findings=(finding,),
    )

    assert decision.action is ExecutionAction.COMPLETE
    assert decision.dispositions[0].disposition is FindingDisposition.BACKLOG
    assert decision.backlog[0].finding_id == finding.id


def test_cycle_three_completion_requires_all_criteria_and_zero_blockers() -> None:
    policy = ExecutionPolicy()

    complete = policy.evaluate(
        criterion_results=(
            CriterionResult("criterion-a", passed=True),
            CriterionResult("criterion-b", passed=True),
        ),
        findings=(),
    )
    incomplete = policy.evaluate(
        criterion_results=(
            CriterionResult("criterion-a", passed=True),
            CriterionResult("criterion-b", passed=False),
        ),
        findings=(),
    )

    assert complete.action is ExecutionAction.COMPLETE
    assert complete.is_complete
    assert incomplete.action is ExecutionAction.VERIFY_REMAINING
    assert not incomplete.is_complete
