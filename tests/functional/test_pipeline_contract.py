from __future__ import annotations

import json
from pathlib import Path

from gauntlet_guto.pipeline import (
    ArtifactStatus,
    MetaPromptArtifact,
    PlanArtifact,
    ReviewReceipt,
    ReviewVerdict,
    SkillReceipt,
)


ROOT = Path(__file__).parents[2]


def _receipt(skill: str) -> SkillReceipt:
    return SkillReceipt(skill, f"artifacts/receipts/{skill}.json")


def test_pipeline_artifacts_round_trip_and_plan_binds_exact_metaprompt_hash() -> None:
    metaprompt = MetaPromptArtifact(
        goal="Build the requested capability",
        real_bar="The accepted behavior is proven by tests",
        rules=("No Council", "No provider API"),
        boundaries=("Repository-local changes only",),
        accepted_amendments=("Defer low findings",),
        exploration_refs=("artifacts/exploration.md",),
        skill_receipts=(
            _receipt("context-engineering"),
            _receipt("idea-refine"),
            _receipt("interview-me"),
        ),
        prompt_text="Produce the final plan from this goal and bar.",
        status=ArtifactStatus.READY,
    )
    restored_meta = MetaPromptArtifact.from_json(metaprompt.canonical_json())

    plan = PlanArtifact(
        metaprompt_hash=restored_meta.metaprompt_hash,
        clarification_receipts=(_receipt("clarification-plan"),),
        planning_receipt=_receipt("planning-and-task-breakdown"),
        plan_text="T01 implement the contract; T02 prove it.",
        task_ids=("T01", "T02"),
        final_review_receipts=(
            ReviewReceipt(
                reviewer_id="independent-reviewer",
                producer_id="planner",
                verdict=ReviewVerdict.PASS,
                artifact_ref="artifacts/reviews/plan.json",
            ),
        ),
        status=ArtifactStatus.READY,
    )
    restored_plan = PlanArtifact.from_json(plan.canonical_json())

    assert restored_meta == metaprompt
    assert restored_plan == plan
    assert restored_plan.metaprompt_hash == metaprompt.metaprompt_hash
    assert restored_plan.is_execution_ready


def test_pipeline_schema_declares_three_cycles_without_provider_or_round_count() -> None:
    schema = json.loads(
        (ROOT / "schemas" / "pipeline.schema.json").read_text(encoding="utf-8")
    )
    rendered = json.dumps(schema, sort_keys=True).lower()

    assert {"metaprompt", "plan", "execution_policy"} <= set(schema["$defs"])
    assert "context-engineering" in rendered
    assert "planning-and-task-breakdown" in rendered
    assert "critical" in rendered and "automatic_backlog" in rendered
    assert "provider" not in rendered
    assert "council" not in rendered
    assert "round_count" not in rendered
