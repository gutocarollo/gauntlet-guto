from __future__ import annotations

from pathlib import Path

from gauntlet_guto.knowledge import build_knowledge_context


def test_context_engineering_is_the_only_route_without_wiki_signals(tmp_path: Path) -> None:
    context = build_knowledge_context(tmp_path)

    assert context.enabled is False
    assert context.routes == ("context-engineering",)
    assert context.signals == ()
    assert context.canonical_doc_refs == ()
    assert context.index_refs == ()
    assert context.drift_refs == ()


def test_existing_signals_enable_repo_wiki_curator_after_context_engineering(
    tmp_path: Path,
) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "SCHEMA.md").write_text("# Schema\n", encoding="utf-8")
    (docs / "index.md").write_text("# Index\n", encoding="utf-8")
    (docs / "log.md").write_text("# Log\n", encoding="utf-8")
    (tmp_path / ".codegraph").mkdir()

    context = build_knowledge_context(tmp_path)

    assert context.enabled is True
    assert context.routes == ("context-engineering", "repo-wiki-curator")
    assert context.signals == (
        ".codegraph/",
        "docs/SCHEMA.md",
        "docs/index.md",
        "docs/log.md",
    )
    assert context.canonical_doc_refs == ("docs/SCHEMA.md", "docs/log.md")
    assert context.index_refs == ("docs/index.md",)


def test_explicit_enable_routes_curator_without_mutating_repository(tmp_path: Path) -> None:
    before = tuple(tmp_path.iterdir())

    context = build_knowledge_context(tmp_path, enabled=True)

    assert context.enabled is True
    assert context.routes == ("context-engineering", "repo-wiki-curator")
    assert context.drift_refs == (
        "missing:docs/SCHEMA.md",
        "missing:docs/index.md",
        "missing:docs/log.md",
    )
    assert tuple(tmp_path.iterdir()) == before


def test_unindexed_markdown_is_reported_as_bounded_drift(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "SCHEMA.md").write_text("# Schema\n", encoding="utf-8")
    (docs / "index.md").write_text(
        "# Index\n\n- [Known](known.md)\n", encoding="utf-8"
    )
    (docs / "log.md").write_text("# Log\n", encoding="utf-8")
    (docs / "known.md").write_text("# Known\n", encoding="utf-8")
    for number in range(6):
        (docs / f"orphan-{number}.md").write_text("# Orphan\n", encoding="utf-8")

    context = build_knowledge_context(tmp_path, max_refs=3)

    assert context.drift_refs == (
        "unindexed:docs/orphan-0.md",
        "unindexed:docs/orphan-1.md",
        "unindexed:docs/orphan-2.md",
    )
    assert context.truncated is True
    assert len(context.canonical_doc_refs) <= 3
    assert len(context.index_refs) <= 3
    assert len(context.drift_refs) <= 3


def test_context_is_stable_and_does_not_follow_symlinks(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "SCHEMA.md").write_text("# Schema\n", encoding="utf-8")
    (docs / "index.md").write_text("# Index\n", encoding="utf-8")
    (docs / "log.md").write_text("# Log\n", encoding="utf-8")
    external = tmp_path / "external.md"
    external.write_text("# External\n", encoding="utf-8")
    (docs / "linked.md").symlink_to(external)

    first = build_knowledge_context(tmp_path)
    second = build_knowledge_context(tmp_path)

    assert first == second
    assert "unindexed:docs/linked.md" not in first.drift_refs


def test_category_indexes_do_not_break_sibling_document_discovery(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    architecture = docs / "architecture"
    audit = docs / "audit"
    architecture.mkdir(parents=True)
    audit.mkdir()
    (docs / "SCHEMA.md").write_text("# Schema\n", encoding="utf-8")
    (docs / "index.md").write_text("# Index\n", encoding="utf-8")
    (docs / "log.md").write_text("# Log\n", encoding="utf-8")
    (architecture / "index.md").write_text("# Architecture\n", encoding="utf-8")
    (audit / "finding.md").write_text("# Finding\n", encoding="utf-8")

    context = build_knowledge_context(tmp_path)

    assert "unindexed:docs/audit/finding.md" in context.drift_refs
