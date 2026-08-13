# Definition and approval

Use this procedure only after the parent skill was invoked explicitly. `PLAN_READY`
is the conversational handoff for the definition; the persisted runtime status
remains `DRAFT` until exact-hash approval.

## 1. Build the definition

Before implementation, capture the original request byte-for-byte and explore the
repository, data, constraints, and reusable components needed to remove material
ambiguity. Create a UTF-8 JSON definition containing only:

```json
{
  "objective": "One concrete outcome",
  "criteria": [
    {
      "id": "criterion-1",
      "statement": "Observable behavior that must hold",
      "proof_contract": {
        "proof_type": "command",
        "procedure": "Exact command or inspection procedure",
        "success_condition": "Observable passing result"
      }
    }
  ],
  "boundaries": {
    "in_scope": ["Named files, systems, or responsibilities"],
    "out_of_scope": ["Explicit exclusions"],
    "constraints": ["Safety, time, and preservation constraints"]
  }
}
```

Every criterion needs a proof type, executable or inspectable procedure, and an
unambiguous success condition. Resolve material choices before declaring the
definition ready. Definition work may write only run-local state; it may not
implement the requested product change.

## 2. Create or amend a draft

For a new run:

```text
python3 -m gauntlet_guto --store .gauntlet/runs start --run-id <run-id> --session-id <session-id> --request-file <request-file> --definition <definition-json>
```

Use the exact Codex session id supplied by the explicit-activation hook context;
do not invent one or select a recent session. The hook emits that context only
for a prompt beginning with `$gauntlet-guto`, and creates no run by itself.

For a material amendment:

```text
python3 -m gauntlet_guto --store .gauntlet/runs define <run-id> --definition <definition-json>
```

Inspect the canonical result:

```text
python3 -m gauntlet_guto --store .gauntlet/runs status <run-id>
```

Confirm that the status remains `DRAFT`, record the version, and copy the exact current `contract_hash`.
Present the plan, proof contracts, boundaries, budget,
and hash. End with `PLAN_READY` and wait; do not implement yet.

## 3. Bind the one required approval

Approval is valid only when the user's message identifies the exact current
`contract_hash`. Then run:

```text
python3 -m gauntlet_guto --store .gauntlet/runs approve <run-id> --hash <contract-hash>
```

Re-read status. Continue only when status is `ACTIVE`, `approved_hash` equals the
current contract hash, and `approved_at` is present. A stale hash is rejected. A
material amendment creates a new version, clears the approval, and requires a new
`PLAN_READY` handoff.

Without another human gate, bind the now-approved run to the exact current Codex
session from the activation context:

```text
python3 -m gauntlet_guto --store .gauntlet/runs activate <run-id> --session-id <session-id> --repository-root .
```

This is a local lifecycle step, not a second approval. It creates the compact
recovery capsule and makes the three hooks effective only for that exact binding.

## 4. Continue inside the envelope

Once active, execute without intermediate human gates while work stays inside the
approved objective, criteria, boundaries, and budget. Select the cheapest adequate
evidence for each open criterion; zero delegated agents is valid. Persist evidence,
gaps, and next action so resumption does not require replaying the transcript.

Request a new decision only when the contract must change materially, a required
credential is unavailable, or an irreversible action falls outside the approved
boundaries. Otherwise keep working until the accepted criteria are evidenced or an
explicit runtime termination condition is reached.
