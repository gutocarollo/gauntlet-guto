"""Bounded, read-only repository knowledge discovery and skill routing."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path


_SIGNAL_PATHS = (
    ".codegraph",
    "docs/SCHEMA.md",
    "docs/index.md",
    "docs/log.md",
)
_CANONICAL_PATHS = (
    "README.md",
    "AGENTS.md",
    "docs/SCHEMA.md",
    "docs/log.md",
)
_REQUIRED_WIKI_PATHS = (
    "docs/SCHEMA.md",
    "docs/index.md",
    "docs/log.md",
)


@dataclass(frozen=True, slots=True)
class KnowledgeContext:
    """Small navigation artifact; paths are repository-relative references."""

    enabled: bool
    routes: tuple[str, ...]
    signals: tuple[str, ...]
    canonical_doc_refs: tuple[str, ...]
    index_refs: tuple[str, ...]
    drift_refs: tuple[str, ...]
    truncated: bool = False


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _bounded(values: list[str], limit: int) -> tuple[tuple[str, ...], bool]:
    unique = sorted(set(values))
    return tuple(unique[:limit]), len(unique) > limit


def _markdown_files(root: Path) -> list[Path]:
    docs = root / "docs"
    if not docs.is_dir() or docs.is_symlink():
        return []
    return sorted(
        path
        for path in docs.rglob("*.md")
        if path.is_file() and not path.is_symlink()
    )


def _index_files(root: Path, markdown: list[Path]) -> list[Path]:
    return [
        path
        for path in markdown
        if path.name == "index.md" and path.is_relative_to(root / "docs")
    ]


def _is_referenced(path: Path, root: Path, index_files: list[Path]) -> bool:
    repository_ref = _relative(path, root)
    for index in index_files:
        text = index.read_text(encoding="utf-8", errors="replace")
        local_ref = Path(os.path.relpath(path, index.parent)).as_posix()
        if repository_ref in text or local_ref in text:
            return True
    return False


def build_knowledge_context(
    repository: str | Path,
    *,
    enabled: bool = False,
    max_refs: int = 32,
) -> KnowledgeContext:
    """Discover bounded wiki context without mutating files or invoking a model.

    ``context-engineering`` is always first. ``repo-wiki-curator`` is routed only
    when explicitly enabled or when a repository already advertises wiki/index
    signals. The returned references are navigation hints, not proof that docs
    match current code.
    """

    if isinstance(max_refs, bool) or not isinstance(max_refs, int) or max_refs < 1:
        raise ValueError("max_refs must be a positive integer")

    root = Path(repository).resolve()
    signals: list[str] = []
    for relative in _SIGNAL_PATHS:
        candidate = root / relative
        if candidate.exists() and not candidate.is_symlink():
            signals.append(f"{relative}/" if candidate.is_dir() else relative)

    active = enabled or bool(signals)
    routes = (
        ("context-engineering", "repo-wiki-curator")
        if active
        else ("context-engineering",)
    )
    if not active:
        return KnowledgeContext(False, routes, (), (), (), ())

    markdown = _markdown_files(root)
    indexes = _index_files(root, markdown)
    canonical = [
        relative
        for relative in _CANONICAL_PATHS
        if (root / relative).is_file() and not (root / relative).is_symlink()
    ]
    index_refs = [_relative(path, root) for path in indexes]

    drift = [
        f"missing:{relative}"
        for relative in _REQUIRED_WIKI_PATHS
        if not (root / relative).is_file() or (root / relative).is_symlink()
    ]
    exempt = {
        "docs/SCHEMA.md",
        "docs/log.md",
        *index_refs,
    }
    drift.extend(
        f"unindexed:{_relative(path, root)}"
        for path in markdown
        if _relative(path, root) not in exempt
        and not _is_referenced(path, root, indexes)
    )

    canonical_refs, canonical_truncated = _bounded(canonical, max_refs)
    bounded_indexes, indexes_truncated = _bounded(index_refs, max_refs)
    bounded_drift, drift_truncated = _bounded(drift, max_refs)
    return KnowledgeContext(
        enabled=True,
        routes=routes,
        signals=tuple(sorted(signals)),
        canonical_doc_refs=canonical_refs,
        index_refs=bounded_indexes,
        drift_refs=bounded_drift,
        truncated=canonical_truncated or indexes_truncated or drift_truncated,
    )
