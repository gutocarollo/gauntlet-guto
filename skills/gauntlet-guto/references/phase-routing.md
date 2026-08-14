# Skill graph routing

The root maps composable capabilities. The preferred edge is a default, never an
access restriction:

| Runtime stage | Preferred installed capability | Provider-native fallback |
|---|---|---|
| definition | `guto-plan` | create or revise the current contract |
| work | `guto-build` | implement the smallest approved package |
| verify | `guto-verify` | execute the proof contract and record artifacts |
| review | `guto-review` only by trigger | skip when low-risk hard evidence is sufficient |

Cycle 1 actually loops `idea-refine ↔ interview-me/clarification-plan` after a
focused `context-engineering` pass, then emits `METAPROMPT_READY`. Cycle 2 runs in
the user's fresh agent and actually loops
`clarification-plan ↔ planning-and-task-breakdown`, then performs one independent
final plan review and emits `PLAN_READY`.

After exact plan-hash approval, Cycle 3 uses the default graph
`guto-build → guto-verify → guto-review`. Do not merely suggest an edge: invoke
the selected skill now. A blocking review finding routes to `guto-build`, then
back through Verify and Review. A failed or stale criterion without a repair
finding routes to `guto-verify`. Non-blocking findings go to backlog; all-green
evidence with no blockers terminates the graph.

Every Guto node remains free to invoke Plan, Build, Verify, Review, or itself.
The default graph is a convergence policy, not a fixed phase allowlist. The
adapter detects the available skill paths; the Codex root performs invocations
using the active subscription and carries the compact graph handoff.

Repository knowledge routes through `context-engineering` first and adds
`repo-wiki-curator` only when the user requests curation or the repository already
exposes wiki/index signals. See [Knowledge routing](knowledge-routing.md).

The adapter never edits external skills and never calls a model API. A technical
repair inside the approved contract becomes a hard-gap package. Any change to
objective, criteria, boundary, provider, or budget pauses for approval of a new
contract hash.
