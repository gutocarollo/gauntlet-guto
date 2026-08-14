---
name: gauntlet-guto
description: Explicit three-cycle MetaPrompt, plan, and autonomous execution graph. Use only when the user invokes `$gauntlet-guto`.
---

# Gauntlet Guto

Start only from explicit `$gauntlet-guto`. Read [Definition and approval](references/definition.md)
before changing definition or approval state.

## Three-cycle contract

1. **MetaPrompt:** use `context-engineering` to seed discovery, then actually loop
   `idea-refine ↔ interview-me/clarification-plan` until Goal, Real Bar, Rules,
   Boundaries and material decisions are explicit. Persist the MetaPrompt, return
   `METAPROMPT_READY`, and stop this cycle without implementing product code.
2. **Plan:** in the fresh agent started by the user, execute that exact MetaPrompt.
   Actually loop `clarification-plan ↔ planning-and-task-breakdown` until the plan
   is decision-complete, then obtain one independent final plan review.
3. Present the exact current plan/contract hash with literal status `PLAN_READY`,
   then end this cycle. A stale or missing hash leaves the run in `DRAFT`.
4. After the exact hash is approved and status becomes `ACTIVE`, run the automatic
   `guto-build → guto-verify → guto-review` graph. Do not merely suggest the next
   edge: invoke the selected skill now and continue in the same run.
5. A `CRITICAL`, `BLOCKING`, `HIGH`, or `REQUIRED` finding routes to the smallest
   useful repair and then Verify/Review again. Every other finding is appended to
   the explicit backlog and never forces another execution pass.
6. Finish only when every approved criterion has current passing evidence and no
   blocking finding remains. There is no iteration counter or reviewer quorum.
7. Return to `PLAN_READY` only when Goal, Real Bar, criteria, boundaries, or budget
   must change materially. The replacement contract receives a new hash.

## Execution discipline

- Resume an already `ACTIVE` run without asking for the same approval again.
- Every installed Guto Skill is a composable node that may route to any node,
  including itself. Node order is policy, not access.
- Choose the smallest action and evidence that advances an unproven criterion.
- Keep request, contract, state, evidence, gaps, and next action bound to the run.
- Preserve existing commits and unrelated working-tree changes.
- Pause only for a material contract change, an unavailable required credential,
  or an irreversible action outside the approved boundaries.
- `gauntlet-guto pause <run-id> --reason <text>` pauses for 24 hours by default;
  expiry never resumes work without an explicit `resume`.
- Repository-wiki is conditional. Never claim unsupported runtime results.

After activation, read [Autonomous execution protocol](references/execution.md)
and [Skill graph routing](references/phase-routing.md) completely. Read critic
policy only on a material trigger; keep its detail out of unrelated contexts.
