---
name: gauntlet-guto
description: Use only when the user explicitly invokes `$gauntlet-guto` to define or execute a bounded, hash-approved plan. Do not select for ordinary questions or coding tasks.
---

# Gauntlet Guto

Start this workflow only from the explicit `$gauntlet-guto` invocation. Read
[Definition and approval](references/definition.md) completely before changing
definition state or accepting an approval.

## Contract

1. Preserve the original request verbatim and explore enough to define a complete
   objective, acceptance criteria with proof contracts, boundaries, and budget.
2. Persist the definition as a `DRAFT`. Product implementation is not allowed in
   this stage; only local definition state may change.
3. Present the exact current contract hash with the literal status `PLAN_READY`,
   then end the turn.
4. Accept approval only when the user names that exact hash. A stale or missing
   hash leaves the run in `DRAFT`.
5. After the exact hash is approved and status becomes `ACTIVE`, continue
   autonomously inside the approved contract. Do not request approval between
   ordinary work or verification steps.
6. Return to `PLAN_READY` only when objective, criteria, boundaries, or budget
   must change materially. The replacement contract receives a new hash.

## Execution discipline

- Resume an already `ACTIVE` run without asking for the same approval again.
- Choose the smallest action and evidence capable of advancing an unproven
  criterion. Delegation is optional.
- Keep request, contract, state, evidence, gaps, and next action bound to the run.
- Preserve existing commits and unrelated working-tree changes.
- Pause only for a material contract change, an unavailable required credential,
  or an irreversible action outside the approved boundaries.
- Never claim a missing runtime capability or unsupported result.

After activation, read [Autonomous execution protocol](references/execution.md)
completely. Read the phase-routing reference when selecting an installed Guto
Skill, and read the critic policy only when a material critic trigger exists.

The references own command syntax and detailed policies; do not copy that detail
back into this file or repeatedly inject it into every specialist.
