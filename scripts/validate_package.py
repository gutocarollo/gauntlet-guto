#!/usr/bin/env python3
"""Validate the repository plugin surface and optional built archives.

The validator is intentionally read-only and uses only the Python standard
library.  Running it without archive arguments validates the checkout, which
makes it useful before a build.  Passing wheel/sdist paths adds archive checks
without extracting untrusted members.
"""

from __future__ import annotations

import argparse
import ast
from dataclasses import dataclass
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import tarfile
import tomllib
from typing import Callable, Iterable, Mapping, Sequence
from urllib.parse import unquote, urlsplit
import zipfile


DEFAULT_ROOT = Path(__file__).resolve().parents[1]
PUBLIC_SCHEMA_PATHS = (
    "schemas/evidence.schema.json",
    "schemas/run.schema.json",
    "schemas/state.schema.json",
)
SUPPORTED_HOOK_EVENTS = frozenset(
    {"UserPromptSubmit", "PreCompact", "SessionStart"}
)
EXPECTED_AGENTS = {
    "gauntlet-scout.toml": "read-only",
    "gauntlet-builder.toml": "workspace-write",
    "gauntlet-advisor.toml": "read-only",
    "gauntlet-critic.toml": "read-only",
}
MODEL_PACKAGES = frozenset({"agents", "anthropic", "openai", "openai-agents"})
MODEL_SECRET_NAMES = frozenset(
    {
        "OPENAI" + "_API" + "_KEY",
        "ANTHROPIC" + "_API" + "_KEY",
        "CLAUDE" + "_API" + "_KEY",
    }
)
RUNTIME_COMPONENTS = frozenset(
    {".gauntlet", ".harness", ".git", ".venv", ".pytest_cache", "__pycache__", "artifacts"}
)
RUNTIME_FILENAMES = frozenset(
    {
        "capsule.json",
        "contract.json",
        "events.jsonl",
        "inbox.jsonl",
        "requests.jsonl",
        "state.json",
        "transcript.json",
        "transcript.jsonl",
    }
)
SECRET_FILENAMES = frozenset(
    {".env", "credentials.json", "secrets.json", "token.json"}
)
SECRET_SUFFIXES = frozenset({".key", ".p12", ".pem", ".pfx"})
ARCHIVE_MEMBER_LIMIT = 16 * 1024 * 1024
ARCHIVE_TOTAL_LIMIT = 128 * 1024 * 1024
INLINE_LINK = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
REFERENCE_LINK = re.compile(r"^\s*\[[^\]]+\]:\s*(\S+)", re.MULTILINE)
SAFE_HOOK_COMMAND = re.compile(
    r"^python3 \$\{PLUGIN_ROOT\}/hooks/([A-Za-z_][A-Za-z0-9_]*\.py)$"
)
HIGH_CONFIDENCE_SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(rb"\bAKIA[A-Z0-9]{16}\b"),
    re.compile(rb"\bgh[pousr]_[A-Za-z0-9]{36,}\b"),
)


@dataclass(frozen=True, slots=True, order=True)
class Issue:
    """One deterministic validation failure."""

    code: str
    path: str
    message: str

    def render(self) -> str:
        return f"ERROR [{self.code}] {self.path}: {self.message}"


class Collector:
    def __init__(self) -> None:
        self.issues: list[Issue] = []
        self.checks = 0

    def check(self, condition: bool, code: str, path: str, message: str) -> None:
        self.checks += 1
        if not condition:
            self.issues.append(Issue(code, path, message))

    def fail(self, code: str, path: str, message: str) -> None:
        self.check(False, code, path, message)


def _read_text(root: Path, relative: str, collector: Collector) -> str | None:
    path = root / relative
    collector.check(path.is_file(), "SRC001", relative, "required file is missing")
    if not path.is_file():
        return None
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        collector.fail("SRC002", relative, f"cannot read UTF-8 text: {exc}")
        return None


def _read_json(root: Path, relative: str, collector: Collector) -> object | None:
    text = _read_text(root, relative, collector)
    if text is None:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        collector.fail("SRC003", relative, f"invalid JSON: {exc}")
        return None


def _read_toml(root: Path, relative: str, collector: Collector) -> dict[str, object] | None:
    text = _read_text(root, relative, collector)
    if text is None:
        return None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        collector.fail("SRC004", relative, f"invalid TOML: {exc}")
        return None


def _mapping(value: object) -> Mapping[str, object] | None:
    return value if isinstance(value, Mapping) else None


def _normalise_dependency(requirement: object) -> str:
    if not isinstance(requirement, str):
        return ""
    match = re.match(r"\s*([A-Za-z0-9_.-]+)", requirement)
    return match.group(1).casefold() if match else ""


def _walk_keys(value: object) -> Iterable[str]:
    if isinstance(value, Mapping):
        for key, child in value.items():
            yield str(key).casefold()
            yield from _walk_keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk_keys(child)


def _validate_manifests(root: Path, collector: Collector) -> tuple[str, str]:
    pyproject = _read_toml(root, "pyproject.toml", collector)
    manifest = _read_json(root, ".codex-plugin/plugin.json", collector)
    marketplace = _read_json(root, ".agents/plugins/marketplace.json", collector)

    project: Mapping[str, object] = {}
    if pyproject is not None:
        project = _mapping(pyproject.get("project")) or {}
    name = str(project.get("name", ""))
    version = str(project.get("version", ""))
    collector.check(name == "gauntlet-guto", "MAN001", "pyproject.toml", "project name must be gauntlet-guto")
    collector.check(bool(re.fullmatch(r"\d+\.\d+\.\d+", version)), "MAN002", "pyproject.toml", "project version must be a three-part release")
    collector.check(project.get("license") == "MIT", "MAN003", "pyproject.toml", "project license must be MIT")
    dependency_values = project.get("dependencies", [])
    if not isinstance(dependency_values, list):
        collector.fail("MAN013", "pyproject.toml", "project dependencies must be a list")
        dependency_values = []
    dependencies = {_normalise_dependency(item) for item in dependency_values}
    collector.check(dependencies.isdisjoint(MODEL_PACKAGES), "EXE001", "pyproject.toml", "core must not depend on a model SDK")

    plugin = _mapping(manifest) or {}
    collector.check(plugin.get("name") == name, "MAN004", ".codex-plugin/plugin.json", "plugin name must match pyproject")
    collector.check(plugin.get("version") == version, "MAN005", ".codex-plugin/plugin.json", "plugin version must match pyproject")
    collector.check(plugin.get("skills") == "./skills/", "MAN006", ".codex-plugin/plugin.json", "skills path must be ./skills/")
    collector.check(plugin.get("license") == "MIT", "MAN007", ".codex-plugin/plugin.json", "plugin license must be MIT")
    collector.check("hooks" not in plugin, "MAN008", ".codex-plugin/plugin.json", "hooks are auto-discovered from hooks/hooks.json")
    collector.check(not (root / ".codex-plugin" / "hooks.json").exists(), "MAN009", ".codex-plugin/hooks.json", "unsupported legacy hook location must not exist")

    market = _mapping(marketplace) or {}
    plugins = market.get("plugins")
    first = plugins[0] if isinstance(plugins, list) and len(plugins) == 1 else None
    entry = _mapping(first) or {}
    source = _mapping(entry.get("source")) or {}
    collector.check(market.get("name") == name, "MAN010", ".agents/plugins/marketplace.json", "marketplace name must match project")
    collector.check(entry.get("name") == name, "MAN011", ".agents/plugins/marketplace.json", "marketplace must expose exactly this plugin")
    collector.check(source == {"source": "local", "path": "./"}, "MAN012", ".agents/plugins/marketplace.json", "marketplace source must be the repository root")
    return name, version


def _validate_skill(root: Path, collector: Collector) -> None:
    skill = _read_text(root, "skills/gauntlet-guto/SKILL.md", collector) or ""
    metadata = _read_text(root, "skills/gauntlet-guto/agents/openai.yaml", collector) or ""
    collector.check(bool(re.search(r"(?m)^name:\s*gauntlet-guto\s*$", skill)), "SKL001", "skills/gauntlet-guto/SKILL.md", "skill frontmatter name is missing")
    collector.check("explicit" in skill.casefold() and "$gauntlet-guto" in skill, "SKL002", "skills/gauntlet-guto/SKILL.md", "skill must require explicit invocation")
    collector.check(bool(re.search(r"(?m)^\s*allow_implicit_invocation:\s*false\s*$", metadata)), "SKL003", "skills/gauntlet-guto/agents/openai.yaml", "implicit invocation must be disabled")
    collector.check("$gauntlet-guto" in metadata, "SKL004", "skills/gauntlet-guto/agents/openai.yaml", "default prompt must explicitly name the skill")


def _validate_agents(root: Path, collector: Collector) -> None:
    agent_root = root / ".codex" / "agents"
    actual = {path.name for path in agent_root.glob("*.toml")} if agent_root.is_dir() else set()
    collector.check(actual == set(EXPECTED_AGENTS), "AGT001", ".codex/agents", f"expected exactly four agent configs, found {sorted(actual)}")
    forbidden_keys = {"model", "model_reasoning_effort", "reasoning_effort"}
    for filename, sandbox in EXPECTED_AGENTS.items():
        relative = f".codex/agents/{filename}"
        payload = _read_toml(root, relative, collector)
        if payload is None:
            continue
        instructions = payload.get("developer_instructions")
        collector.check(payload.get("name") == filename.removesuffix(".toml"), "AGT002", relative, "agent name must match its filename")
        collector.check(payload.get("sandbox_mode") == sandbox, "AGT003", relative, f"sandbox_mode must be {sandbox}")
        keys = set(_walk_keys(payload))
        collector.check(keys.isdisjoint(forbidden_keys), "AGT004", relative, "model and reasoning pins are forbidden")
        collector.check(isinstance(instructions, str) and "do not spawn or resume another agent" in instructions.casefold(), "AGT005", relative, "child agents must be forbidden from dispatching children")
        collector.check("council" not in str(instructions).casefold(), "EXE002", relative, "agent config must not dispatch or require a Council")

    registry = _read_text(root, "src/gauntlet_guto/agents/registry.py", collector) or ""
    roles = _read_text(root, "src/gauntlet_guto/agents/roles.py", collector) or ""
    collector.check("requester_depth >= 1" in registry and "child cannot dispatch child" in registry, "AGT006", "src/gauntlet_guto/agents/registry.py", "runtime must enforce maximum delegation depth one")
    for role in ("SCOUT", "BUILDER", "ADVISOR", "CRITIC"):
        collector.check(bool(re.search(rf"(?m)^\s*{role}\s*=", roles)), "AGT007", "src/gauntlet_guto/agents/roles.py", f"role {role} is missing")


def _validate_hooks(root: Path, collector: Collector) -> None:
    value = _read_json(root, "hooks/hooks.json", collector)
    payload = _mapping(value) or {}
    hooks = _mapping(payload.get("hooks")) or {}
    events = set(hooks)
    collector.check(events == set(SUPPORTED_HOOK_EVENTS), "HOK001", "hooks/hooks.json", f"hook events must be exactly {sorted(SUPPORTED_HOOK_EVENTS)}")
    collector.check("Stop" not in events, "HOK002", "hooks/hooks.json", "a global Stop hook is forbidden")

    for event, registrations in hooks.items():
        collector.check(event in SUPPORTED_HOOK_EVENTS, "HOK003", "hooks/hooks.json", f"unsupported hook event {event}")
        if not isinstance(registrations, list):
            collector.fail("HOK004", "hooks/hooks.json", f"registrations for {event} must be a list")
            continue
        for registration in registrations:
            registration_map = _mapping(registration)
            handlers = registration_map.get("hooks") if registration_map else None
            if not isinstance(handlers, list):
                collector.fail("HOK005", "hooks/hooks.json", f"{event} registration has no command list")
                continue
            for handler in handlers:
                handler_map = _mapping(handler) or {}
                command = handler_map.get("command")
                match = SAFE_HOOK_COMMAND.fullmatch(command) if isinstance(command, str) else None
                collector.check(handler_map.get("type") == "command" and match is not None, "HOK006", "hooks/hooks.json", f"{event} must use one safe Python plugin command")
                if match is not None:
                    relative = f"hooks/{match.group(1)}"
                    collector.check((root / relative).is_file(), "HOK007", relative, "hook command target does not exist")


def _validate_provenance(root: Path, collector: Collector, project_name: str) -> None:
    license_text = _read_text(root, "LICENSE", collector) or ""
    third_party = _read_text(root, "THIRD_PARTY_LICENSES.md", collector) or ""
    value = _read_json(root, "PROVENANCE.json", collector)
    provenance = _mapping(value) or {}
    project = _mapping(provenance.get("project")) or {}
    components_value = provenance.get("components")
    components = components_value if isinstance(components_value, list) else []

    collector.check("MIT License" in license_text and "Permission is hereby granted" in license_text, "LIC001", "LICENSE", "full MIT license text is required")
    collector.check(project.get("name") == project_name and project.get("license") == "MIT", "PRV001", "PROVENANCE.json", "provenance project identity/license must match")
    collector.check(provenance.get("schema_version") == 1, "PRV002", "PROVENANCE.json", "unsupported provenance schema")
    by_name = {
        str(component.get("name")): component
        for item in components
        if (component := _mapping(item)) is not None
    }
    collector.check(set(by_name) == {"gauntlet-guto core", "guto-skills", "orions-belt"}, "PRV003", "PROVENANCE.json", "component inventory must be exact")
    core = by_name.get("gauntlet-guto core", {})
    collector.check(core.get("relationship") == "original implementation" and core.get("copied_files") == [], "PRV004", "PROVENANCE.json", "MIT core must remain an original clean-room implementation")
    for component_name in ("guto-skills", "orions-belt"):
        component = by_name.get(component_name, {})
        snapshot = component.get("snapshot")
        collector.check(isinstance(snapshot, str) and bool(re.fullmatch(r"[0-9a-f]{40}", snapshot)), "PRV005", "PROVENANCE.json", f"{component_name} needs an exact 40-character snapshot")
        collector.check(component.get("copied_files") == [], "PRV006", "PROVENANCE.json", f"{component_name} copied_files must remain empty unless attribution is updated")
        collector.check(component_name.casefold() in third_party.casefold(), "LIC002", "THIRD_PARTY_LICENSES.md", f"{component_name} attribution is missing")
        license_id = component.get("license")
        collector.check(isinstance(license_id, str) and license_id.casefold() in third_party.casefold(), "LIC003", "THIRD_PARTY_LICENSES.md", f"{component_name} license identifier is missing")


def _link_target(raw: str) -> str:
    target = raw.strip()
    if target.startswith("<") and ">" in target:
        return target[1 : target.index(">")]
    return target.split(maxsplit=1)[0] if target else ""


def _validate_markdown_links(root: Path, collector: Collector) -> None:
    ignored = {".git", ".venv", ".pytest_cache", ".gauntlet", ".harness", "artifacts", "build", "dist"}
    markdown_files = sorted(
        path
        for path in root.rglob("*.md")
        if not any(part in ignored for part in path.relative_to(root).parts)
    )
    root_resolved = root.resolve()
    for document in markdown_files:
        relative = document.relative_to(root).as_posix()
        try:
            text = document.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            collector.fail("LNK001", relative, f"cannot read Markdown: {exc}")
            continue
        raw_targets = INLINE_LINK.findall(text) + REFERENCE_LINK.findall(text)
        for raw in raw_targets:
            target = _link_target(raw)
            if not target or target.startswith("#"):
                continue
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc:
                continue
            path_text = unquote(parsed.path)
            if not path_text:
                continue
            target_path = Path(path_text)
            collector.check(not target_path.is_absolute(), "LNK002", relative, f"local link must be relative: {target}")
            if target_path.is_absolute():
                continue
            candidate = (document.parent / target_path).resolve()
            within_root = candidate == root_resolved or root_resolved in candidate.parents
            collector.check(within_root, "LNK003", relative, f"local link escapes repository: {target}")
            if within_root:
                collector.check(candidate.exists(), "LNK004", relative, f"broken local link: {target}")


def _python_imports(text: str) -> set[str]:
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return set()
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".", 1)[0].casefold() for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            imports.add(node.module.split(".", 1)[0].casefold())
    return imports


def _validate_no_executable_provider(root: Path, collector: Collector) -> None:
    executable_roots = [root / "src", root / "hooks", root / "scripts"]
    for base in executable_roots:
        if not base.exists():
            continue
        for path in sorted(base.rglob("*.py")):
            relative = path.relative_to(root).as_posix()
            if relative == "scripts/validate_package.py":
                continue
            lowered_parts = {part.casefold() for part in path.relative_to(root).parts}
            collector.check(lowered_parts.isdisjoint({"claude", "anthropic", "council"}), "EXE003", relative, "provider/Council executable path is forbidden")
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                collector.fail("EXE004", relative, f"cannot inspect executable source: {exc}")
                continue
            imports = _python_imports(text)
            collector.check(imports.isdisjoint(MODEL_PACKAGES), "EXE005", relative, f"model SDK import is forbidden: {sorted(imports & MODEL_PACKAGES)}")
            collector.check(not any(name in text for name in MODEL_SECRET_NAMES), "EXE006", relative, "model API credential access is forbidden")
            collector.check(not re.search(r"subprocess\s*\.\s*(?:run|Popen).*?\bclaude\b", text, re.IGNORECASE | re.DOTALL), "EXE007", relative, "Claude CLI adapter is not part of the MVP")
            collector.check(
                not (
                    {"anthropic", "claude", "council"}
                    & set(re.findall(r"[a-z]+", text.casefold()))
                ),
                "EXE012",
                relative,
                "Python execution surface contains a deferred provider/Council token",
            )

    forbidden_paths = []
    for base in (root / "src", root / "hooks", root / "skills", root / ".codex"):
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if any(token in part.casefold() for part in path.relative_to(root).parts for token in ("claude", "council")):
                forbidden_paths.append(path.relative_to(root).as_posix())
    collector.check(not forbidden_paths, "EXE008", ".", f"executable provider/Council surfaces found: {forbidden_paths}")
    collector.check(not (root / ".claude").exists(), "EXE009", ".claude", "Claude runtime adapter is deferred to backlog")

    prompt_surfaces = [
        *sorted((root / "skills").rglob("*.md")),
        *sorted((root / ".codex" / "agents").glob("*.toml")),
    ]
    positive_provider_dispatch = re.compile(
        r"\b(?:invoke|run|call|dispatch|spawn|route(?:\s+to)?)\s+"
        r"(?:a\s+|the\s+)?(?:claude|anthropic|council)\b",
        re.IGNORECASE,
    )
    for path in prompt_surfaces:
        relative = path.relative_to(root).as_posix()
        text = path.read_text(encoding="utf-8")
        collector.check(
            positive_provider_dispatch.search(text) is None,
            "EXE010",
            relative,
            "executable prompt must not dispatch Claude, Anthropic, or a Council",
        )
        collector.check(
            not any(name in text for name in MODEL_SECRET_NAMES),
            "EXE011",
            relative,
            "executable prompt must not request model API credentials",
        )


def _validate_backlog(root: Path, collector: Collector) -> None:
    backlog = _read_text(root, "docs/backlog.md", collector) or ""
    match = re.search(r"(?m)^\|\s*B01\s*\|([^\n]+)$", backlog)
    row = match.group(0).casefold() if match else ""
    collector.check(bool(match) and "claude" in row and "subscription" in row, "BLG001", "docs/backlog.md", "Claude subscription adapter must remain an explicit B01 backlog item")


def _validate_source_hygiene(root: Path, collector: Collector) -> None:
    ignored = _read_text(root, ".gitignore", collector) or ""
    required_ignores = (
        ".gauntlet/",
        ".harness/runs/",
        "artifacts/",
        ".env",
        "*.key",
        "*.pem",
    )
    for pattern in required_ignores:
        collector.check(
            pattern in ignored,
            "SRC005",
            ".gitignore",
            f"runtime/private pattern is not ignored: {pattern}",
        )

    excluded = {
        ".git",
        ".venv",
        ".pytest_cache",
        ".gauntlet",
        ".harness",
        "artifacts",
        "build",
        "dist",
    }
    private_paths: list[str] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(root)
        if any(part in excluded for part in relative.parts):
            continue
        filename = path.name.casefold()
        if (
            filename in SECRET_FILENAMES
            or path.suffix.casefold() in SECRET_SUFFIXES
            or filename.startswith(".env.")
            or filename in RUNTIME_FILENAMES
            or (
                "transcript" in filename
                and path.suffix.casefold() in {".json", ".jsonl", ".md", ".txt"}
            )
        ):
            private_paths.append(relative.as_posix())
    collector.check(
        not private_paths,
        "SRC006",
        ".",
        f"runtime/private files exist on the distributable source surface: {private_paths}",
    )

    smoke = _read_text(root, "scripts/clean_install_smoke.py", collector) or ""
    collector.check(
        "F-DST-001" in smoke and "run_clean_install_smoke" in smoke,
        "DST001",
        "scripts/clean_install_smoke.py",
        "clean-install J0/J1 smoke entrypoint is missing",
    )


def _validate_schema_inventory(root: Path, collector: Collector) -> None:
    """Require source-only schemas on the checkout/sdist distribution surface."""

    for schema_path in PUBLIC_SCHEMA_PATHS:
        schema = _read_json(root, schema_path, collector)
        collector.check(
            _mapping(schema) is not None,
            "SCH001",
            schema_path,
            "public schema must exist as a valid JSON object",
        )


def validate_repository(root: str | Path = DEFAULT_ROOT) -> tuple[Issue, ...]:
    """Return all source/plugin validation issues without mutating the checkout."""

    repository = Path(root).resolve()
    collector = Collector()
    collector.check(repository.is_dir(), "SRC000", str(repository), "repository root is not a directory")
    if not repository.is_dir():
        return tuple(collector.issues)
    name, _version = _validate_manifests(repository, collector)
    _validate_skill(repository, collector)
    _validate_agents(repository, collector)
    _validate_hooks(repository, collector)
    _validate_provenance(repository, collector, name)
    _validate_markdown_links(repository, collector)
    _validate_no_executable_provider(repository, collector)
    _validate_backlog(repository, collector)
    _validate_source_hygiene(repository, collector)
    _validate_schema_inventory(repository, collector)
    return tuple(sorted(set(collector.issues)))


@dataclass(frozen=True, slots=True)
class ArchiveMember:
    name: str
    size: int
    is_file: bool
    unsafe_type: str | None
    read: Callable[[], bytes]


def _read_zip_member(
    archive: Path,
    index: int,
    expected_name: str,
    expected_size: int,
) -> bytes:
    """Read one already-approved ZIP member with a hard decompression bound."""

    with zipfile.ZipFile(archive) as handle:
        infos = handle.infolist()
        if index >= len(infos):
            raise zipfile.BadZipFile("archive member inventory changed")
        info = infos[index]
        if info.filename != expected_name or info.file_size != expected_size:
            raise zipfile.BadZipFile("archive member metadata changed")
        with handle.open(info) as stream:
            data = stream.read(ARCHIVE_MEMBER_LIMIT + 1)
    if len(data) != expected_size:
        raise zipfile.BadZipFile("archive member size does not match metadata")
    return data


def _zip_members(archive: Path) -> list[ArchiveMember]:
    members: list[ArchiveMember] = []
    with zipfile.ZipFile(archive) as handle:
        for index, info in enumerate(handle.infolist()):
            unix_mode = info.external_attr >> 16
            unsafe_type = "symbolic link" if stat.S_ISLNK(unix_mode) else None
            members.append(
                ArchiveMember(
                    info.filename,
                    info.file_size,
                    not info.is_dir(),
                    unsafe_type,
                    lambda archive=archive, index=index, name=info.filename, size=info.file_size: _read_zip_member(
                        archive, index, name, size
                    ),
                )
            )
    return members


def _read_tar_member(
    archive: Path,
    index: int,
    expected_name: str,
    expected_size: int,
) -> bytes:
    """Read one already-approved TAR member with a hard decompression bound."""

    with tarfile.open(archive, mode="r:*") as handle:
        infos = handle.getmembers()
        if index >= len(infos):
            raise tarfile.ReadError("archive member inventory changed")
        info = infos[index]
        if info.name != expected_name or info.size != expected_size or not info.isfile():
            raise tarfile.ReadError("archive member metadata changed")
        extracted = handle.extractfile(info)
        if extracted is None:
            raise tarfile.ReadError("archive file member cannot be read")
        data = extracted.read(ARCHIVE_MEMBER_LIMIT + 1)
    if len(data) != expected_size:
        raise tarfile.ReadError("archive member size does not match metadata")
    return data


def _tar_members(archive: Path) -> list[ArchiveMember]:
    members: list[ArchiveMember] = []
    with tarfile.open(archive, mode="r:*") as handle:
        for index, info in enumerate(handle.getmembers()):
            unsafe_type = None
            if not (info.isfile() or info.isdir()):
                unsafe_type = "link/device/special member"
            members.append(
                ArchiveMember(
                    info.name,
                    info.size,
                    info.isfile(),
                    unsafe_type,
                    lambda archive=archive, index=index, name=info.name, size=info.size: _read_tar_member(
                        archive, index, name, size
                    ),
                )
            )
    return members


def _safe_archive_path(name: str) -> PurePosixPath | None:
    if not name or "\x00" in name or "\\" in name or name.startswith("/"):
        return None
    raw_parts = name.rstrip("/").split("/")
    if not raw_parts or any(part in {"", ".", ".."} for part in raw_parts):
        return None
    path = PurePosixPath(name)
    if path.parts and re.fullmatch(r"[A-Za-z]:", path.parts[0]):
        return None
    return path


def _archive_logical_path(path: PurePosixPath) -> PurePosixPath:
    """Strip the conventional single top-level sdist directory."""

    if len(path.parts) > 1 and re.fullmatch(r"gauntlet[_-]guto-\d+\.\d+\.\d+", path.parts[0]):
        return PurePosixPath(*path.parts[1:])
    return path


def _archive_source_is_executable(path: PurePosixPath) -> bool:
    parts = path.parts
    return bool(
        path.suffix == ".py"
        and parts
        and parts[0] in {"src", "hooks", "scripts", "gauntlet_guto"}
    )


def _validate_member_content(member: ArchiveMember, logical: PurePosixPath, archive: Path, collector: Collector) -> None:
    if not member.is_file or member.size > ARCHIVE_MEMBER_LIMIT:
        return
    try:
        data = member.read()
    except (
        OSError,
        KeyError,
        RuntimeError,
        tarfile.TarError,
        zipfile.BadZipFile,
    ) as exc:
        collector.fail(
            "ARC003",
            f"{archive}:{member.name}",
            f"cannot read approved archive member: {exc}",
        )
        return
    for pattern in HIGH_CONFIDENCE_SECRET_PATTERNS:
        collector.check(pattern.search(data) is None, "ARC010", f"{archive}:{member.name}", "high-confidence secret material found")
    if (
        _archive_source_is_executable(logical)
        and logical.as_posix() != "scripts/validate_package.py"
    ):
        try:
            text = data.decode("utf-8")
        except UnicodeError:
            collector.fail("ARC011", f"{archive}:{member.name}", "Python source is not UTF-8")
            return
        imports = _python_imports(text)
        collector.check(imports.isdisjoint(MODEL_PACKAGES), "ARC012", f"{archive}:{member.name}", "archive contains a model SDK import")
        collector.check(not any(name in text for name in MODEL_SECRET_NAMES), "ARC013", f"{archive}:{member.name}", "archive contains model API credential access")
        words = set(re.findall(r"[a-z]+", text.casefold()))
        collector.check(
            not ({"anthropic", "claude", "council"} & words),
            "ARC017",
            f"{archive}:{member.name}",
            "archive contains an executable provider/Council surface",
        )


def _expected_core_modules(root: Path) -> set[str]:
    source = root / "src" / "gauntlet_guto"
    return {
        (PurePosixPath("gauntlet_guto") / path.relative_to(source).as_posix()).as_posix()
        for path in source.rglob("*.py")
    }


def _validate_wheel_contents(root: Path, archive: Path, logical_names: set[str], collector: Collector) -> None:
    expected = _expected_core_modules(root)
    missing = sorted(expected - logical_names)
    collector.check(not missing, "WHL001", str(archive), f"wheel is missing core modules: {missing}")
    collector.check(any(re.fullmatch(r"gauntlet_guto-[^/]+\.dist-info/METADATA", name) for name in logical_names), "WHL002", str(archive), "wheel METADATA is missing")
    collector.check(any(re.fullmatch(r"gauntlet_guto-[^/]+\.dist-info/WHEEL", name) for name in logical_names), "WHL003", str(archive), "wheel WHEEL metadata is missing")
    collector.check(any(re.fullmatch(r"gauntlet_guto-[^/]+\.dist-info/RECORD", name) for name in logical_names), "WHL004", str(archive), "wheel RECORD is missing")
    collector.check(any(".dist-info/licenses/LICENSE" in name for name in logical_names), "WHL005", str(archive), "wheel must carry the MIT LICENSE")
    unexpected = sorted(
        name
        for name in logical_names
        if not name.startswith("gauntlet_guto/")
        and not re.match(r"^gauntlet_guto-[^/]+\.dist-info/", name)
    )
    collector.check(not unexpected, "WHL006", str(archive), f"wheel contains unexpected top-level content: {unexpected}")


def _validate_sdist_contents(root: Path, archive: Path, logical_names: set[str], collector: Collector) -> None:
    expected = {
        "LICENSE",
        "README.md",
        "pyproject.toml",
        *PUBLIC_SCHEMA_PATHS,
        *{
            (PurePosixPath("src/gauntlet_guto") / path.relative_to(root / "src" / "gauntlet_guto").as_posix()).as_posix()
            for path in (root / "src" / "gauntlet_guto").rglob("*.py")
        },
    }
    missing = sorted(expected - logical_names)
    collector.check(not missing, "SDT001", str(archive), f"sdist is missing required core files: {missing}")


def validate_archive(archive: str | Path, root: str | Path = DEFAULT_ROOT) -> tuple[Issue, ...]:
    """Inspect a wheel or source archive without extracting it."""

    repository = Path(root).resolve()
    path = Path(archive).resolve()
    collector = Collector()
    collector.check(path.is_file(), "ARC001", str(path), "archive does not exist")
    if not path.is_file():
        return tuple(collector.issues)
    try:
        if path.suffix == ".whl" or path.suffix == ".zip":
            members = _zip_members(path)
            kind = "wheel" if path.suffix == ".whl" else "zip"
        elif path.name.endswith((".tar.gz", ".tgz", ".tar")):
            members = _tar_members(path)
            kind = "sdist"
        else:
            collector.fail("ARC002", str(path), "supported formats are .whl, .zip, .tar.gz, .tgz, and .tar")
            return tuple(collector.issues)
    except (OSError, tarfile.TarError, zipfile.BadZipFile, RuntimeError) as exc:
        collector.fail("ARC003", str(path), f"cannot read archive: {exc}")
        return tuple(collector.issues)

    total_size = sum(max(member.size, 0) for member in members)
    metadata_safe = total_size <= ARCHIVE_TOTAL_LIMIT
    collector.check(metadata_safe, "ARC004", str(path), f"uncompressed archive exceeds {ARCHIVE_TOTAL_LIMIT} bytes")
    seen: set[str] = set()
    logical_names: set[str] = set()
    approved_content: list[tuple[ArchiveMember, PurePosixPath]] = []
    for member in members:
        safe = _safe_archive_path(member.name)
        collector.check(safe is not None, "ARC005", f"{path}:{member.name}", "unsafe or non-portable archive path")
        if safe is None:
            metadata_safe = False
            continue
        normalised = safe.as_posix()
        unique = normalised not in seen
        collector.check(unique, "ARC006", f"{path}:{member.name}", "duplicate archive member")
        metadata_safe = metadata_safe and unique
        seen.add(normalised)
        safe_type = member.unsafe_type is None
        collector.check(safe_type, "ARC007", f"{path}:{member.name}", member.unsafe_type or "unsafe archive member")
        metadata_safe = metadata_safe and safe_type
        safe_size = 0 <= member.size <= ARCHIVE_MEMBER_LIMIT
        collector.check(safe_size, "ARC008", f"{path}:{member.name}", f"member size must be between 0 and {ARCHIVE_MEMBER_LIMIT} bytes")
        metadata_safe = metadata_safe and safe_size
        logical = _archive_logical_path(safe)
        logical_names.add(logical.as_posix())
        lowered_parts = {part.casefold() for part in logical.parts}
        filename = logical.name.casefold()
        forbidden_runtime = bool(lowered_parts & RUNTIME_COMPONENTS) or filename in RUNTIME_FILENAMES
        forbidden_secret = filename in SECRET_FILENAMES or logical.suffix.casefold() in SECRET_SUFFIXES or filename.startswith(".env.")
        raw_transcript = "transcript" in filename and logical.suffix.casefold() in {".json", ".jsonl", ".txt", ".md"}
        collector.check(not forbidden_runtime, "ARC009", f"{path}:{member.name}", "runtime state/evidence must not ship")
        collector.check(not forbidden_secret, "ARC014", f"{path}:{member.name}", "credential/secret file must not ship")
        collector.check(not raw_transcript, "ARC015", f"{path}:{member.name}", "raw transcript must not ship")
        executable_provider_path = _archive_source_is_executable(logical) and any(
            token in part.casefold()
            for part in logical.parts
            for token in ("claude", "council", "anthropic")
        )
        collector.check(not executable_provider_path, "ARC016", f"{path}:{member.name}", "executable Claude/Council/model adapter must not ship")
        path_safe = not (
            forbidden_runtime
            or forbidden_secret
            or raw_transcript
            or executable_provider_path
        )
        metadata_safe = metadata_safe and path_safe
        approved_content.append((member, logical))

    if kind == "wheel":
        _validate_wheel_contents(repository, path, logical_names, collector)
    elif kind == "sdist":
        _validate_sdist_contents(repository, path, logical_names, collector)
    if metadata_safe:
        for member, logical in approved_content:
            _validate_member_content(member, logical, path, collector)
    return tuple(sorted(set(collector.issues)))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archives", nargs="*", type=Path, help="optional wheel/sdist archives to inspect")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="repository root (defaults to this script's parent)")
    parser.add_argument("--require-archives", action="store_true", help="fail when no archive path was supplied")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    issues = list(validate_repository(args.root))
    if args.require_archives and not args.archives:
        issues.append(Issue("ARC000", ".", "at least one archive path is required"))
    for archive in args.archives:
        issues.extend(validate_archive(archive, args.root))
    unique = sorted(set(issues))
    if unique:
        for issue in unique:
            print(issue.render(), file=sys.stderr)
        print(f"PACKAGE-VALIDATION: FAIL ({len(unique)} issue(s))", file=sys.stderr)
        return 1
    scope = (
        f"repository + {len(args.archives)} archive(s)"
        if args.archives
        else "source repository"
    )
    print(f"PACKAGE-VALIDATION: PASS ({scope})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
