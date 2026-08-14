# Phase routing

The root maps capabilities, not mandatory agent calls:

| Runtime stage | Preferred installed capability | Provider-native fallback |
|---|---|---|
| definition | `guto-plan` | create an explicit contract and stop at `PLAN_READY` |
| work | `guto-build` | implement the smallest approved package |
| verify | `guto-verify` | execute the proof contract and record artifacts |
| review | `guto-review` only by trigger | skip when low-risk hard evidence is sufficient |

Cycle 1 routes through `context-engineering` → `idea-refine` → conditional
`interview-me`/`clarification-plan`. Cycle 2 routes through conditional
`clarification-plan` → `planning-and-task-breakdown` → one independent final plan
review. The adapter discovers these capabilities but never invokes them itself.

Repository knowledge routes through `context-engineering` first and adds
`repo-wiki-curator` only when the user requests curation or the repository already
exposes wiki/index signals. See [Knowledge routing](knowledge-routing.md).

The adapter only detects and names skills. It never edits them and never calls a
model API. A technical repair inside the approved contract becomes a hard-gap
package. Any change to objective, criteria, boundary, provider, or budget pauses
for approval of a new contract hash.
