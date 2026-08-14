# Optional repository knowledge routing

Repository knowledge is a bounded exploration profile, not a universal gate.
It never replaces direct source, test, or runtime evidence.

## Order

1. Run `context-engineering` first for every Gauntlet definition/planning pass.
2. Inspect the repository with `build_knowledge_context()`.
3. Route `repo-wiki-curator` only when the caller enables the profile or the
   repository contains at least one signal:
   - `docs/SCHEMA.md`
   - `docs/index.md`
   - `docs/log.md`
   - `.codegraph/`
4. Read only the returned canonical, index, and drift references needed for the
   current question. A truncated result requires a narrower follow-up query; it
   does not authorize loading the whole documentation tree.

## Contract

`KnowledgeContext` is deterministic and read-only. It contains:

- `routes`: always begins with `context-engineering`; the curator is optional;
- `signals`: repository capabilities that caused automatic routing;
- `canonical_doc_refs`: existing project rules and temporal log references;
- `index_refs`: category/root indexes that navigate the wiki;
- `drift_refs`: missing wiki primitives or Markdown not referenced by an index;
- `truncated`: whether any reference class exceeded the caller's bound.

The detector does not create, rename, delete, or rewrite documentation, does not
follow symlinked docs, and does not invoke a model. A curator may propose or
perform changes only under the active task's normal mutation authority.

## Non-goals

- No mandatory wiki pass for repositories without signals or an explicit opt-in.
- No claim that indexed documentation matches current code.
- No automatic CodeGraph initialization; absence is reported by
  `context-engineering` as `UNAVAILABLE`.
- No full-document injection into a run capsule; store references and read on
  demand.
