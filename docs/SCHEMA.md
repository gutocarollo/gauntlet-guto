---
title: Repository documentation schema
status: canon
updated: 2026-08-13
scope: docs
---

# Repository documentation schema

This repository uses a small temporal wiki so agents can navigate current
contracts without loading the entire documentation tree. Git remains the archive.

## Naming and temporal classes

- `living`: current reference, named `kebab-case.md` without a date.
- `event`: point-in-time record, named `YYYY-MM-DD-kebab-case.md`.
- `sequenced`: ordered series, named `NNNN-kebab-case.md`.
- `README.md`, `SCHEMA.md`, `AGENTS.md`, `CLAUDE.md`, and `LICENSE.md` are the
  only uppercase naming exceptions.

Existing documents are indexed in place. Renames are incremental, one file at a
time, and are never required merely to enable the knowledge profile.

## Frontmatter

New docs carry `title`, `status`, `updated`, and `scope`. Allowed statuses are
`canon`, `active`, `superseded`, `historico`, and `proposta`. Existing documents
without frontmatter remain valid indexed legacy; they are migrated only when
edited for a substantive reason.

## Indexing

Every document belongs in both its category `index.md` and the append-only
[`log.md`](log.md). [`index.md`](index.md) is the root navigation surface.
An index records the document's status; an index entry does not prove the code
implements its claims.

## Curation and pruning

Curate with `repo-wiki-curator` only when explicitly enabled or when wiki signals
already exist. Compare claims with source/tests before promoting a document to
`canon`. Resolved generated artifacts or superseded records may leave the working
tree only through an authorized, recoverable Git change; no bulk renames or
deletions are part of routine context discovery.
