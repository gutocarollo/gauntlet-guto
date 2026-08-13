#!/usr/bin/env python3
from _entrypoint import load_runtime, run

load_runtime()
from gauntlet_guto.hook_runtime import handle_session_start

raise SystemExit(run(handle_session_start))

