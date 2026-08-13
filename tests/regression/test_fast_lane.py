from __future__ import annotations

import ast
import os
from pathlib import Path
import subprocess
import sys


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
