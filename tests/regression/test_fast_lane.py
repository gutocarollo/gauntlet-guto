from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]


def test_r_fast_001_status_without_invocation_is_read_only(tmp_path: Path) -> None:
    environment = os.environ.copy()
    source_root = Path(__file__).parents[2] / "src"
    environment["PYTHONPATH"] = os.pathsep.join(
        part
        for part in (str(source_root), environment.get("PYTHONPATH", ""))
        if part
    )

    for command in ("status", "list"):
        result = subprocess.run(
            [sys.executable, "-m", "gauntlet_guto", command],
            cwd=tmp_path,
            env=environment,
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
        )

        assert result.returncode == 0
        assert result.stdout == "no runs\n"
        assert result.stderr == ""
    assert not (tmp_path / ".gauntlet").exists()
    assert list(tmp_path.iterdir()) == []

    cli_path = source_root / "gauntlet_guto" / "cli.py"
    module = ast.parse(cli_path.read_text(encoding="utf-8"))
    imported_roots = {
        alias.name.split(".", 1)[0]
        for node in ast.walk(module)
        if isinstance(node, ast.Import)
        for alias in node.names
    }
    imported_roots.update(
        node.module.split(".", 1)[0]
        for node in ast.walk(module)
        if isinstance(node, ast.ImportFrom) and node.module
    )
    assert imported_roots.isdisjoint(
        {"anthropic", "httpx", "openai", "requests", "socket", "subprocess", "urllib"}
    )
    assert "spawn_agent" not in cli_path.read_text(encoding="utf-8")


def test_r_fast_002_real_prompt_hook_is_a_noop_for_ordinary_prompt(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "ordinary-repository"
    repo.mkdir()
    event = {
        "session_id": "ordinary-session",
        "cwd": str(repo),
        "hook_event_name": "UserPromptSubmit",
        "prompt": "Explain this function in one paragraph.",
    }

    result = subprocess.run(
        [sys.executable, str(ROOT / "hooks/request_capture.py")],
        cwd=repo,
        input=json.dumps(event),
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )

    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == ""
    assert not (repo / ".gauntlet").exists()
    assert list(repo.iterdir()) == []


def test_r_fast_003_user_prompt_hook_has_no_unsupported_matcher() -> None:
    configured = json.loads((ROOT / "hooks/hooks.json").read_text(encoding="utf-8"))
    groups = configured["hooks"]["UserPromptSubmit"]

    assert len(groups) == 1
    assert "matcher" not in groups[0]
    assert groups[0]["hooks"] == [
        {
            "type": "command",
            "command": "python3 ${PLUGIN_ROOT}/hooks/request_capture.py",
            "timeout": 5,
        }
    ]
