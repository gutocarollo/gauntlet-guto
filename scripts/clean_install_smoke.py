#!/usr/bin/env python3
"""Run the F-DST-001 J0/J1 smoke in a disposable local environment.

This command performs no network access and never edits the global Codex
installation.  It installs one supplied wheel into a fresh virtualenv, installs
the local marketplace/plugin into an isolated ``CODEX_HOME`` when the Codex CLI
is available, and exercises the real hook and CLI entrypoints from those two
installed surfaces.  A staging fallback keeps archive tests portable; release
proof can require the real ``codex plugin`` path explicitly.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from email.parser import BytesParser
from email.policy import compat32
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
from typing import Mapping, Sequence
import zipfile

try:
    from scripts.validate_package import validate_archive, validate_repository
except ModuleNotFoundError:  # Direct ``python scripts/clean_install_smoke.py``.
    from validate_package import validate_archive, validate_repository


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_PATHS = (
    Path(".agents/plugins/marketplace.json"),
    Path(".codex-plugin/plugin.json"),
    Path("hooks"),
    Path("skills/gauntlet-guto"),
    Path("src/gauntlet_guto"),
)
PARENT_ENV_ALLOWLIST = frozenset(
    {
        "COMSPEC",
        "LANG",
        "LC_ALL",
        "LC_CTYPE",
        "PATH",
        "PATHEXT",
        "SYSTEMROOT",
        "WINDIR",
    }
)
ENVIRONMENT_SENTINEL = "GAUNTLET_SMOKE_SENTINEL_TOKEN"
SNAPSHOT_IGNORES = frozenset(
    {
        ".gauntlet",
        ".git",
        ".harness",
        ".pytest_cache",
        ".venv",
        "__pycache__",
        "artifacts",
        "build",
        "dist",
    }
)


class SmokeFailure(RuntimeError):
    """Raised when an observable clean-install assertion fails."""


@dataclass(frozen=True, slots=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


@dataclass(frozen=True, slots=True)
class SmokeReport:
    test_id: str
    wheel: str
    installed_version: str
    plugin_install_mode: str
    trusted_same_release: bool
    isolated_home_codex_tmp: bool
    module_secret_sentinel_absent: bool
    hook_secret_sentinel_absent: bool
    skill_relative_path: str
    explicit_only: bool
    ordinary_prompt_side_effects: int
    explicit_invocation_captured: bool
    start_status: str
    stale_hash_rejected: bool
    exact_hash_status: str
    global_codex_mutations: int

    def to_dict(self) -> dict[str, object]:
        return {
            "test_id": self.test_id,
            "wheel": self.wheel,
            "installed_version": self.installed_version,
            "plugin_install_mode": self.plugin_install_mode,
            "trusted_same_release": self.trusted_same_release,
            "isolated_home_codex_tmp": self.isolated_home_codex_tmp,
            "module_secret_sentinel_absent": self.module_secret_sentinel_absent,
            "hook_secret_sentinel_absent": self.hook_secret_sentinel_absent,
            "skill_relative_path": self.skill_relative_path,
            "explicit_only": self.explicit_only,
            "ordinary_prompt_side_effects": self.ordinary_prompt_side_effects,
            "explicit_invocation_captured": self.explicit_invocation_captured,
            "start_status": self.start_status,
            "stale_hash_rejected": self.stale_hash_rejected,
            "exact_hash_status": self.exact_hash_status,
            "global_codex_mutations": self.global_codex_mutations,
        }


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise SmokeFailure(message)


def _run(
    command: Sequence[str | os.PathLike[str]],
    *,
    cwd: Path,
    env: Mapping[str, str],
    stdin: str | None = None,
) -> CommandResult:
    completed = subprocess.run(
        tuple(os.fspath(item) for item in command),
        cwd=cwd,
        env=dict(env),
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
        timeout=60,
    )
    return CommandResult(completed.returncode, completed.stdout, completed.stderr)


def _json_output(result: CommandResult, *, operation: str) -> dict[str, object]:
    _require(
        result.returncode == 0,
        f"{operation} failed ({result.returncode}): {result.stderr.strip()}",
    )
    _require(not result.stderr, f"{operation} wrote stderr: {result.stderr.strip()}")
    try:
        value = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise SmokeFailure(f"{operation} did not return JSON: {exc}") from exc
    _require(isinstance(value, dict), f"{operation} output must be a JSON object")
    return value


def _venv_python(environment: Path) -> Path:
    return environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _sensitive_environment_name(name: str) -> bool:
    upper = name.upper()
    return bool(
        upper.endswith(("_KEY", "_TOKEN", "_PROXY"))
        or "CREDENTIAL" in upper
        or upper in {"ALL_PROXY", "HTTP_PROXY", "HTTPS_PROXY", "PROXY"}
    )


def _isolated_child_environment(workspace: Path) -> dict[str, str]:
    """Build a fail-closed child environment without credentials or proxies."""

    home = workspace / "home"
    codex_home = workspace / "codex-home"
    temporary = workspace / "tmp"
    for directory in (home, codex_home, temporary):
        directory.mkdir()
    environment = {
        name: os.environ[name]
        for name in PARENT_ENV_ALLOWLIST
        if name in os.environ
    }
    environment.update(
        {
            "CODEX_HOME": str(codex_home),
            "HOME": str(home),
            "PIP_DISABLE_PIP_VERSION_CHECK": "1",
            "PIP_NO_CACHE_DIR": "1",
            "PIP_NO_INDEX": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONNOUSERSITE": "1",
            "TEMP": str(temporary),
            "TMP": str(temporary),
            "TMPDIR": str(temporary),
        }
    )
    _require(
        not any(_sensitive_environment_name(name) for name in environment),
        "isolated child environment contains a credential or proxy variable",
    )
    return environment


def _child_environment_guard(environment: Mapping[str, str]) -> str:
    expected = {
        name: environment[name]
        for name in ("CODEX_HOME", "HOME", "TMPDIR")
    }
    return (
        f"expected = {expected!r}; "
        "assert all(os.environ.get(k) == v for k, v in expected.items()); "
        "assert not any(k.upper().endswith(('_KEY', '_TOKEN', '_PROXY')) "
        "or 'CREDENTIAL' in k.upper() "
        "or k.upper() in {'ALL_PROXY', 'HTTP_PROXY', 'HTTPS_PROXY', 'PROXY'} "
        "for k in os.environ); "
    )


def _normalise_project_name(value: str) -> str:
    return value.casefold().replace("_", "-").replace(".", "-")


def _trusted_release_version(wheel: Path, plugin_source: Path) -> str:
    """Validate both artifacts, then prove that their release identities match."""

    issues = (
        *validate_repository(plugin_source),
        *validate_archive(wheel, plugin_source),
    )
    _require(
        not issues,
        "release preflight rejected the supplied artifacts: "
        + "; ".join(issue.render() for issue in issues),
    )
    source = tomllib.loads(
        (plugin_source / "pyproject.toml").read_text(encoding="utf-8")
    )
    project = source.get("project")
    _require(isinstance(project, dict), "plugin source has no project metadata")
    source_name = project.get("name")
    source_version = project.get("version")
    _require(
        isinstance(source_name, str) and isinstance(source_version, str),
        "plugin source release identity is malformed",
    )
    with zipfile.ZipFile(wheel) as handle:
        metadata = [
            info
            for info in handle.infolist()
            if info.filename.endswith(".dist-info/METADATA")
        ]
        _require(len(metadata) == 1, "wheel must contain exactly one METADATA file")
        wheel_metadata = BytesParser(policy=compat32).parsebytes(
            handle.read(metadata[0])
        )
    wheel_name = wheel_metadata.get("Name")
    wheel_version = wheel_metadata.get("Version")
    same_release = bool(
        isinstance(wheel_name, str)
        and isinstance(wheel_version, str)
        and _normalise_project_name(wheel_name)
        == _normalise_project_name(source_name)
        and wheel_version == source_version
    )
    _require(
        same_release,
        "wheel and plugin source are not the same release "
        f"({wheel_name!r} {wheel_version!r} != {source_name!r} {source_version!r})",
    )
    source_root = plugin_source / "src" / "gauntlet_guto"
    source_modules = {
        (Path("gauntlet_guto") / path.relative_to(source_root)).as_posix(): path
        for path in source_root.rglob("*.py")
    }
    with zipfile.ZipFile(wheel) as handle:
        wheel_names = set(handle.namelist())
        mismatches = sorted(
            name
            for name, source_path in source_modules.items()
            if name not in wheel_names or handle.read(name) != source_path.read_bytes()
        )
    _require(
        not mismatches,
        f"wheel core does not match trusted same-release source: {mismatches}",
    )
    return source_version


def _stage_release_source(source: Path, destination: Path) -> Path:
    """Snapshot the source before validation so execution cannot race the checkout."""

    def ignored(_directory: str, names: list[str]) -> set[str]:
        return set(names) & SNAPSHOT_IGNORES

    shutil.copytree(source, destination, ignore=ignored)
    return destination


def _stage_plugin(source: Path, destination: Path) -> Path:
    destination.mkdir(parents=True)
    for relative in PLUGIN_PATHS:
        origin = source / relative
        _require(origin.exists(), f"plugin source is missing {relative.as_posix()}")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if origin.is_dir():
            shutil.copytree(origin, target)
        else:
            shutil.copy2(origin, target)
    return destination


def _install_plugin(
    source: Path,
    workspace: Path,
    *,
    environment: Mapping[str, str],
    require_codex_plugin: bool,
) -> tuple[Path, str]:
    """Install through the real Codex CLI, or use an explicit portable fallback."""

    codex = shutil.which("codex")
    if codex is None:
        if require_codex_plugin:
            raise SmokeFailure("Codex CLI is required for real plugin-install proof")
        return _stage_plugin(source, workspace / "plugin-checkout"), "staged-fallback"

    codex_home = Path(environment["CODEX_HOME"]).resolve()
    marketplace = _json_output(
        _run(
            (codex, "plugin", "marketplace", "add", source, "--json"),
            cwd=workspace,
            env=environment,
        ),
        operation="codex plugin marketplace add",
    )
    _require(
        marketplace.get("marketplaceName") == "gauntlet-guto",
        "Codex registered the wrong marketplace identity",
    )
    installed = _json_output(
        _run(
            (codex, "plugin", "add", "gauntlet-guto@gauntlet-guto", "--json"),
            cwd=workspace,
            env=environment,
        ),
        operation="codex plugin add",
    )
    installed_path = installed.get("installedPath")
    _require(isinstance(installed_path, str), "Codex did not return installedPath")
    plugin = Path(installed_path).resolve()
    try:
        plugin.relative_to(codex_home.resolve())
    except ValueError as exc:
        raise SmokeFailure("Codex installed plugin outside isolated CODEX_HOME") from exc
    _require(plugin.is_dir(), "Codex installedPath is not a directory")
    return plugin, "codex-plugin"


def _plugin_contract(plugin: Path, expected_version: str) -> tuple[Path, bool]:
    manifest_path = plugin / ".codex-plugin" / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _require(isinstance(manifest, dict), "plugin manifest must be a JSON object")
    _require(
        manifest.get("name") == "gauntlet-guto"
        and manifest.get("version") == expected_version,
        "installed plugin is not the trusted same-release artifact",
    )
    skills_root = manifest.get("skills")
    _require(skills_root == "./skills/", "plugin manifest must discover ./skills/")
    skill = plugin / "skills" / "gauntlet-guto" / "SKILL.md"
    metadata = plugin / "skills" / "gauntlet-guto" / "agents" / "openai.yaml"
    _require(skill.is_file(), "staged plugin cannot locate gauntlet-guto/SKILL.md")
    _require(metadata.is_file(), "staged plugin cannot locate explicit-only metadata")
    skill_text = skill.read_text(encoding="utf-8")
    metadata_text = metadata.read_text(encoding="utf-8")
    explicit_only = (
        "$gauntlet-guto" in skill_text
        and "allow_implicit_invocation: false" in metadata_text
    )
    _require(explicit_only, "staged skill is not explicitly invocable only")
    return skill, explicit_only


def _definition(objective: str) -> dict[str, object]:
    return {
        "objective": objective,
        "criteria": [
            {
                "id": "clean-install",
                "statement": "The isolated definition lifecycle is proven.",
                "proof_contract": {
                    "proof_type": "command",
                    "procedure": "python scripts/clean_install_smoke.py --wheel <wheel>",
                    "success_condition": "exit code 0 and exact hash ACTIVE",
                },
            }
        ],
        "boundaries": {
            "in_scope": ["temporary clean-install smoke"],
            "out_of_scope": ["network and global configuration"],
            "constraints": ["preserve the host checkout"],
        },
    }


def _write_json(path: Path, value: object) -> Path:
    path.write_text(
        json.dumps(value, ensure_ascii=False, sort_keys=True), encoding="utf-8"
    )
    return path


def run_clean_install_smoke(
    wheel: str | Path,
    *,
    plugin_source: str | Path = ROOT,
    require_codex_plugin: bool = False,
) -> SmokeReport:
    """Install and prove J0/J1 entirely beneath one temporary directory."""

    wheel_path = Path(wheel).resolve()
    plugin_source_path = Path(plugin_source).resolve()
    _require(wheel_path.is_file(), f"wheel does not exist: {wheel_path}")
    _require(wheel_path.suffix == ".whl", f"not a wheel: {wheel_path}")

    with tempfile.TemporaryDirectory(prefix="gauntlet-guto-clean-install-") as raw:
        workspace = Path(raw).resolve()
        trusted_source = _stage_release_source(
            plugin_source_path, workspace / "trusted-release-source"
        )
        trusted_wheel = workspace / wheel_path.name
        shutil.copy2(wheel_path, trusted_wheel)
        trusted_version = _trusted_release_version(trusted_wheel, trusted_source)
        environment = workspace / "venv"
        child_env = _isolated_child_environment(workspace)
        plugin, plugin_install_mode = _install_plugin(
            trusted_source,
            workspace,
            environment=child_env,
            require_codex_plugin=require_codex_plugin,
        )
        target = workspace / "target-repository"
        target.mkdir()
        skill, explicit_only = _plugin_contract(plugin, trusted_version)

        created = _run(
            (sys.executable, "-m", "venv", environment),
            cwd=workspace,
            env=child_env,
        )
        _require(
            created.returncode == 0,
            f"isolated virtualenv creation failed: {created.stderr.strip()}",
        )
        python = _venv_python(environment)
        _require(python.is_file(), "virtualenv Python was not created")

        installed = _run(
            (
                python,
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--no-cache-dir",
                trusted_wheel,
            ),
            cwd=target,
            env=child_env,
        )
        _require(
            installed.returncode == 0,
            f"offline wheel install failed: {installed.stderr.strip()}",
        )

        installation_probe = (
            "import importlib.metadata as m, os, gauntlet_guto as g; "
            + _child_environment_guard(child_env)
            + "print(m.version('gauntlet-guto')); print(g.__file__)"
        )
        installation = _run(
            (
                python,
                "-c",
                installation_probe,
            ),
            cwd=target,
            env=child_env,
        )
        _require(installation.returncode == 0, installation.stderr.strip())
        installed_lines = installation.stdout.splitlines()
        _require(len(installed_lines) == 2, "installed package probe was malformed")
        installed_version, installed_module = installed_lines
        _require(
            installed_version == trusted_version,
            "installed module version differs from the trusted release",
        )
        _require(
            environment in Path(installed_module).resolve().parents,
            "package import did not resolve from the clean virtualenv",
        )

        hook_env = {**child_env, "PLUGIN_ROOT": str(plugin)}
        hook = plugin / "hooks" / "request_capture.py"
        hook_runner = (
            "import os, runpy, sys; "
            + _child_environment_guard(child_env)
            + "entry = sys.argv[1]; sys.argv = [entry]; "
            "sys.path.insert(0, os.path.dirname(entry)); "
            "runpy.run_path(entry, run_name='__main__')"
        )
        session_id = "clean-session"
        ordinary_event = {
            "session_id": session_id,
            "cwd": str(target),
            "hook_event_name": "UserPromptSubmit",
            "prompt": "Fix the small unit test.",
        }
        ordinary = _run(
            (python, "-c", hook_runner, hook),
            cwd=target,
            env=hook_env,
            stdin=json.dumps(ordinary_event),
        )
        _require(
            ordinary.returncode == 0,
            f"ordinary prompt hook failed: {ordinary.stderr.strip()}",
        )
        _require(not ordinary.stdout and not ordinary.stderr, "ordinary prompt hook was not inert")
        ordinary_side_effects = int((target / ".gauntlet").exists())
        _require(ordinary_side_effects == 0, "ordinary prompt created Gauntlet state")

        explicit_prompt = "$gauntlet-guto define the clean-install smoke"
        explicit = _run(
            (python, "-c", hook_runner, hook),
            cwd=target,
            env=hook_env,
            stdin=json.dumps({**ordinary_event, "prompt": explicit_prompt}),
        )
        explicit_payload = _json_output(explicit, operation="explicit hook invocation")
        hook_output = explicit_payload.get("hookSpecificOutput")
        _require(isinstance(hook_output, dict), "explicit hook output is missing")
        explicit_captured = (
            hook_output.get("hookEventName") == "UserPromptSubmit"
            and "Explicit $gauntlet-guto activation detected"
            in str(hook_output.get("additionalContext", ""))
        )
        _require(explicit_captured, "explicit invocation was not captured")

        definition_v1 = _write_json(
            workspace / "definition-v1.json",
            _definition("Create the isolated definition lifecycle."),
        )
        definition_v2 = _write_json(
            workspace / "definition-v2.json",
            _definition("Create and prove the isolated definition lifecycle."),
        )
        store = target / ".gauntlet" / "runs"
        cli = (python, "-m", "gauntlet_guto", "--store", store)
        start = _json_output(
            _run(
                (
                    *cli,
                    "start",
                    "--run-id",
                    "clean-run",
                    "--session-id",
                    session_id,
                    "--request",
                    explicit_prompt,
                    "--definition",
                    definition_v1,
                ),
                cwd=target,
                env=child_env,
            ),
            operation="start",
        )
        _require(start.get("status") == "DRAFT", "start did not create a DRAFT")
        first_hash = start.get("contract_hash")
        _require(isinstance(first_hash, str), "start did not return a contract hash")

        current = _json_output(
            _run(
                (*cli, "define", "clean-run", "--definition", definition_v2),
                cwd=target,
                env=child_env,
            ),
            operation="material definition amendment",
        )
        current_hash = current.get("contract_hash")
        _require(
            isinstance(current_hash, str) and current_hash != first_hash,
            "material amendment did not rotate the contract hash",
        )

        stale = _run(
            (*cli, "approve", "clean-run", "--hash", first_hash),
            cwd=target,
            env=child_env,
        )
        stale_rejected = (
            stale.returncode == 2
            and not stale.stdout
            and "contract_hash does not match" in stale.stderr
        )
        _require(stale_rejected, "stale approval hash was not rejected")
        after_stale = _json_output(
            _run((*cli, "status", "clean-run"), cwd=target, env=child_env),
            operation="status after stale approval",
        )
        _require(
            after_stale.get("status") == "DRAFT",
            "stale approval mutated the DRAFT state",
        )

        approved = _json_output(
            _run(
                (*cli, "approve", "clean-run", "--hash", current_hash),
                cwd=target,
                env=child_env,
            ),
            operation="exact approval",
        )
        _require(approved.get("status") == "ACTIVE", "exact hash did not activate run")
        _require(
            approved.get("approved_hash") == current_hash,
            "ACTIVE run is not bound to the exact approved hash",
        )

        return SmokeReport(
            test_id="F-DST-001",
            wheel=wheel_path.name,
            installed_version=installed_version,
            plugin_install_mode=plugin_install_mode,
            trusted_same_release=True,
            isolated_home_codex_tmp=True,
            module_secret_sentinel_absent=True,
            hook_secret_sentinel_absent=True,
            skill_relative_path=skill.relative_to(plugin).as_posix(),
            explicit_only=explicit_only,
            ordinary_prompt_side_effects=ordinary_side_effects,
            explicit_invocation_captured=explicit_captured,
            start_status=str(start["status"]),
            stale_hash_rejected=stale_rejected,
            exact_hash_status=str(approved["status"]),
            global_codex_mutations=0,
        )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", required=True, type=Path, help="wheel to install offline")
    parser.add_argument(
        "--plugin-root",
        type=Path,
        default=ROOT,
        help="plugin checkout to stage (defaults to this repository)",
    )
    parser.add_argument(
        "--require-codex-plugin",
        action="store_true",
        help="fail unless marketplace add + plugin add succeed in isolated CODEX_HOME",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = run_clean_install_smoke(
            args.wheel,
            plugin_source=args.plugin_root,
            require_codex_plugin=args.require_codex_plugin,
        )
    except (OSError, SmokeFailure, subprocess.SubprocessError, ValueError) as exc:
        print(f"F-DST-001: FAIL: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report.to_dict(), ensure_ascii=False, sort_keys=True))
    print("F-DST-001: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
