# Conditional critic policy

The deterministic evidence ladder runs first. A single critic is optional and
read-only; it is not a universal phase or an authority over hard evidence.

## Eligible triggers

Dispatch is allowed only for one or more of these material triggers:

- judgment that deterministic checks cannot resolve;
- material risk;
- conflicting current evidence;
- a persistent hard failure needing diagnosis; or
- an explicit `critic_required` contract flag.

Low-risk work with green deterministic evidence skips criticism. An identical
input fingerprint that already has a result also skips another invocation.

## Blind input contract

The capsule contains only run/session identity, objective and rubric keys, the
criteria subset, current artifact/evidence references, and the finding-set key.
It excludes builder reasoning, summaries, transcript history, and tool dumps.

## Output contract

The only verdicts are `PASS | FIX | ABSTAIN`.

- `PASS` has no findings and cannot replace a current deterministic failure.
- `FIX` has at least one finding; every finding names a supplied criterion and
  at least one supplied evidence reference.
- `ABSTAIN` has a concrete insufficiency reason and no finding.

## Recheck and stopping

A corrected artifact for the same objective, rubric, scope, and finding set
resumes the original single critic. A changed objective, rubric, or finding set
requires fresh context. There is no iteration counter and no second critic by
default. The root scheduler decides whether another useful action exists under
the remaining time budget.
