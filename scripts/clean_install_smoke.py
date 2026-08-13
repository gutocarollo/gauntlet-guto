#!/usr/bin/env python3
"""Run the F-DST-001 J0/J1 smoke in a disposable local environment.

This command performs no network access and never invokes or edits a global
Codex installation.  It installs one supplied wheel into a fresh virtualenv,
stages the plugin checkout under a temporary directory, and exercises the
real hook and CLI entrypoints from those two installed surfaces.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Mapping, Sequence
import venv


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_PATHS = (
    Path(".agents/plugins/marketplace.json"),
    Path(".codex-plugin/plugin.json"),
    Path("hooks"),
    Path("skills/gauntlet-guto"),
    Path("src/gauntlet_guto"),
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


def _plugin_contract(plugin: Path) -> tuple[Path, bool]:
    manifest_path = plugin / ".codex-plugin" / "plugin.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    _require(isinstance(manifest, dict), "plugin manifest must be a JSON object")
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
) -> SmokeReport:
    """Install and prove J0/J1 entirely beneath one temporary directory."""

    wheel_path = Path(wheel).resolve()
    plugin_source_path = Path(plugin_source).resolve()
    _require(wheel_path.is_file(), f"wheel does not exist: {wheel_path}")
    _require(wheel_path.suffix == ".whl", f"not a wheel: {wheel_path}")

    with tempfile.TemporaryDirectory(prefix="gauntlet-guto-clean-install-") as raw:
        workspace = Path(raw).resolve()
        environment = workspace / "venv"
        plugin = _stage_plugin(plugin_source_path, workspace / "plugin-checkout")
        target = workspace / "target-repository"
        target.mkdir()
        skill, explicit_only = _plugin_contract(plugin)

        venv.EnvBuilder(with_pip=True, clear=True).create(environment)
        python = _venv_python(environment)
        _require(python.is_file(), "virtualenv Python was not created")

        child_env = dict(os.environ)
        child_env.pop("PYTHONPATH", None)
        child_env.pop("PYTHONHOME", None)
        child_env.update(
            {
                "PIP_DISABLE_PIP_VERSION_CHECK": "1",
                "PIP_NO_CACHE_DIR": "1",
                "PIP_NO_INDEX": "1",
            }
        )
        installed = _run(
            (
                python,
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                "--no-cache-dir",
                wheel_path,
            ),
            cwd=target,
            env=child_env,
        )
        _require(
            installed.returncode == 0,
            f"offline wheel install failed: {installed.stderr.strip()}",
        )

        installation = _run(
            (
                python,
                "-c",
                "import importlib.metadata as m, gauntlet_guto as g; "
                "print(m.version('gauntlet-guto')); print(g.__file__)",
            ),
            cwd=target,
            env=child_env,
        )
        _require(installation.returncode == 0, installation.stderr.strip())
        installed_lines = installation.stdout.splitlines()
        _require(len(installed_lines) == 2, "installed package probe was malformed")
        installed_version, installed_module = installed_lines
        _require(
            environment in Path(installed_module).resolve().parents,
            "package import did not resolve from the clean virtualenv",
        )

        hook_env = {**child_env, "PLUGIN_ROOT": str(plugin)}
        hook = plugin / "hooks" / "request_capture.py"
        session_id = "clean-session"
        ordinary_event = {
            "session_id": session_id,
            "cwd": str(target),
            "hook_event_name": "UserPromptSubmit",
            "prompt": "Fix the small unit test.",
        }
        ordinary = _run(
            (python, hook),
            cwd=target,
            env=hook_env,
            stdin=json.dumps(ordinary_event),
        )
        _require(ordinary.returncode == 0, "ordinary prompt hook failed")
        _require(not ordinary.stdout and not ordinary.stderr, "ordinary prompt hook was not inert")
        ordinary_side_effects = int((target / ".gauntlet").exists())
        _require(ordinary_side_effects == 0, "ordinary prompt created Gauntlet state")

        explicit_prompt = "$gauntlet-guto define the clean-install smoke"
        explicit = _run(
            (python, hook),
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = run_clean_install_smoke(args.wheel, plugin_source=args.plugin_root)
    except (OSError, SmokeFailure, subprocess.SubprocessError, ValueError) as exc:
        print(f"F-DST-001: FAIL: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(report.to_dict(), ensure_ascii=False, sort_keys=True))
    print("F-DST-001: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
