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
    value: Mapping[str, Any] | None = None
    try:
        loaded = json.load(sys.stdin)
        if not isinstance(loaded, dict):
            return 0
        value = loaded
        output = handler(value)
        if isinstance(output, dict):
            sys.stdout.write(json.dumps(output, ensure_ascii=False, separators=(",", ":")))
            sys.stdout.write("\n")
        return 0
    except Exception as exc:
        failure_handler = getattr(handler, "__hook_failure_handler__", None)
        if value is not None and callable(failure_handler):
            try:
                failure_handler(value, exc)
            except Exception:
                pass
        # Optional lifecycle support must never block an ordinary Codex turn.
        return 0
