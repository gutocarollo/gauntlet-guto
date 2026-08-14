---
name: gauntlet-guto
description: Use only when the user explicitly invokes `$gauntlet-guto` to define or execute a bounded, hash-approved plan. Do not select for ordinary questions or coding tasks.
---

# Gauntlet Guto

Start this workflow only from the explicit `$gauntlet-guto` invocation. Read
[Definition and approval](references/definition.md) completely before changing
definition state or accepting an approval.

## Three-cycle contract

1. **MetaPrompt:** run `context-engineering` first. Refine the initial request with
   `idea-refine`, then use `interview-me` or `clarification-plan` only for material
   ambiguity. Persist Goal, Real Bar, Rules, Boundaries, accepted amendments,
   source refs and the resulting MetaPrompt. No product implementation is allowed.
2. **Plan:** a fresh planning identity executes the MetaPrompt. Resolve remaining
   material ambiguity with `clarification-plan`, then use
   `planning-and-task-breakdown`, then one independent final plan review.
3. Present the exact current plan/contract hash with literal status `PLAN_READY`,
   then end the turn. A stale or missing hash leaves the run in `DRAFT`.
4. After the exact hash is approved and status becomes `ACTIVE`, continue
   autonomously inside the approved contract. Do not request approval between
   ordinary work or verification steps.
5. **Execution:** implement the smallest coherent package, run deterministic proof
   first, and invoke a blind/bounded critic only on a material trigger. Findings
   Blocking findings cause targeted repair/re-verification; others become backlog.
6. Return to `PLAN_READY` only when Goal, Real Bar, criteria, boundaries, or budget
   must change materially. The replacement contract receives a new hash.

## Execution discipline

- Resume an already `ACTIVE` run without asking for the same approval again.
- Choose the smallest action and evidence capable of advancing an unproven
  criterion. Delegation is optional.
- Keep request, contract, state, evidence, gaps, and next action bound to the run.
- Preserve existing commits and unrelated working-tree changes.
- Pause only for a material contract change, an unavailable required credential,
  or an irreversible action outside the approved boundaries.
- `gauntlet-guto pause <run-id> --reason <text>` pauses for 24 hours by default;
  expiry never resumes work without an explicit `resume`.
- The repository-wiki profile is conditional, never a universal gate.
- Never claim a missing runtime capability or unsupported result.

After activation, read [Autonomous execution protocol](references/execution.md)
completely. Read the phase-routing reference when selecting an installed Guto
Skill, and read the critic policy only when a material critic trigger exists.

The references own command syntax and detailed policies; do not copy that detail
back into this file or repeatedly inject it into every specialist.
