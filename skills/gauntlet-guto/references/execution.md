# Autonomous execution protocol

Read this file only after the exact current contract hash is approved and the
run is `ACTIVE`. The Codex root thread is the controller; the Python package is
its deterministic policy/evidence layer. Do not claim that Python calls a model
or that subscription token usage is observable.

## Resume the exact run

Load only the bound run's `contract.json`, `state.json`, compact capsule, event
log and referenced artifacts. Confirm that state and contract hashes match. A
different repository, run or Codex session is a no-op unless the user explicitly
invokes `$gauntlet-guto resume <run-id>`.

## Execute one useful edge at a time

1. Turn the still-unproved criteria into small work packages with explicit
   dependencies, ownership, acceptance IDs, estimated seconds and optional
   probe. Prefer the cheapest hard gap or probe that can change evidence.
2. Before every action, check the 7,200-second run deadline. If no time remains,
   preserve the best-known artifact, evidence, backlog and resume cursor, then
   stop `PARTIAL` or `STOPPED` honestly. Pass the exact remaining allowance as
   the action timeout to every worker/verifier command; the executor must enforce
   it. Recheck before verification and reject evidence returned after the deadline.
3. Work directly in the root thread by default. Invoke `guto-build` when
   installed; otherwise perform the same small implementation natively. After
   its handoff, invoke `guto-verify` rather than stopping at a suggested edge.
   Do not delegate because a task sounds complex or because a slot is idle.
4. Fan out only ready packages whose dependencies, writes, resources, mutable
   state and decisions are pairwise independent. Give each builder one ownership
   boundary, criterion subset, artifact list and return schema. Join before
   integration or verification. Coupled concerns keep one sequential owner.
5. Reuse a live specialist thread only when run, contract version, role, scope,
   rubric, artifacts and finding-set remain compatible. Otherwise open one fresh
   provider-local Codex specialist with a compact capsule. Children never spawn
   children. Do not call another provider through a paid API.
6. Run deterministic proof contracts first through `guto-verify` when installed
   or the native equivalent. Evidence must name its input revision and be fresh.
   Reject hard failures, missing proof and regression of the best-known result,
   then invoke `guto-review` with the artifact and evidence.
7. `guto-review` classifies findings. `CRITICAL`, `BLOCKING`, `HIGH`, and
   `REQUIRED` route to targeted `guto-build → guto-verify → guto-review` repair;
   lower severities enter backlog without another pass. Read [Critic
   policy](critic-policy.md) only when a listed material trigger exists. A
   low-risk deterministic pass may skip a separate critic; `guto-review` still
   closes the requested graph wave.
8. On an accepted checkpoint, keep the authoritative result local first. When
   Hindsight is enabled, enqueue only a derived whitelisted event; recall is a
   bounded untrusted hint and retain/flush stays outside the critical path.
9. Count progress only when a package, criterion, evidence record, artifact or
   blocker materially changes. After one zero-delta attempt, require a genuinely
   different strategy. A second zero-delta attempt stops with the preserved
   partial result; it does not start another fixed round.
10. Persist a short capsule with objective/hash, decisions, evidence refs, gaps,
    artifact refs and the single next action before compaction or handoff.
    Explicit `D[n]` answers are derived from the durable verbatim inbox; the
    latest value per decision ID enters the capsule with its request sequence,
    while the raw request text stays out of the normal reinjection path.

Continue these steps without another user gate while they remain inside the
approved objective, proof contracts, boundaries and budget. A material contract
change returns to `PLAN_READY` with a new hash. Missing credentials, irreversible
external actions and business decisions outside the contract become explicit
backlog/blockers; ordinary verification does not.

## Finalize

`SATISFIED` requires current passing evidence for every approved criterion.
Otherwise record `PARTIAL` or `STOPPED`, the exact stop reason, remaining gaps,
best-known reference and resume cursor. Memory health is telemetry, never an
acceptance verdict. Do not add a universal `Stop` hook or a fixed Council loop.
