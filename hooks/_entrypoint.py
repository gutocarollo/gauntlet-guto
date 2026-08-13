"""Shared bootstrap for plugin hook scripts."""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any, Callable, Mapping


def load_runtime() -> None:
    plugin_root = Path(os.environ.get("PLUGIN_ROOT", Path(__file__).parents[1]))
    source = plugin_root / "src"
    if str(source) not in sys.path:
        sys.path.insert(0, str(source))


def run(handler: Callable[[Mapping[str, Any]], object]) -> int:
    try:
        value = json.load(sys.stdin)
        if not isinstance(value, dict):
            return 0
        output = handler(value)
        if isinstance(output, dict):
            sys.stdout.write(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
            sys.stdout.write("\n")
        return 0
    except Exception:
        # Optional lifecycle support must never block an ordinary Codex turn.
        return 0

