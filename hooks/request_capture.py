#!/usr/bin/env python3
from _entrypoint import load_runtime, run

load_runtime()
from gauntlet_guto.hook_runtime import handle_user_prompt

raise SystemExit(run(handle_user_prompt))

