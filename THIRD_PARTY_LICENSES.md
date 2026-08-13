# Third-party licenses and references

Gauntlet-Guto is licensed under the MIT License. The Python runtime declares no
third-party runtime package dependency. This inventory distinguishes tools or
services used around the project from code actually redistributed by it.

## Packaged or development dependencies

| Component | Role | License | Bundled in the Gauntlet-Guto wheel/plugin? | Source |
|---|---|---|---|---|
| Python | runtime, standard library | Python Software Foundation License | required from the host; not bundled | [python/cpython](https://github.com/python/cpython/blob/main/LICENSE) |
| setuptools | PEP 517 build backend | MIT | build requirement; not vendored | [pypa/setuptools](https://github.com/pypa/setuptools/blob/main/LICENSE) |
| build | development distribution builder | MIT | optional development dependency; not vendored | [pypa/build](https://github.com/pypa/build/blob/main/LICENSE) |
| pytest | development test runner | MIT | optional development dependency; not vendored | [pytest-dev/pytest](https://github.com/pytest-dev/pytest/blob/main/LICENSE) |

No OpenAI SDK, Anthropic SDK, Agents SDK or Hindsight client library is a Python
dependency. The optional Hindsight transport is implemented with the Python
standard library against an already-running loopback MCP endpoint.

## External optional service

| Component | Relationship | License | Distribution status | Source |
|---|---|---|---|---|
| Hindsight | optional, non-authoritative memory service reached through MCP | MIT | separate service; not bundled or started by this project | [vectorize-io/hindsight](https://github.com/vectorize-io/hindsight/blob/main/LICENSE) |

The user's Hindsight deployment may itself use model providers or other
dependencies. Their licenses, credentials and operating cost belong to that
deployment and are not changed or represented by Gauntlet-Guto.

## Behavioral references; no copied source

`PROVENANCE.json` is the machine-readable authority for source provenance. At
the current release it records zero copied files for both references below.

| Reference | Snapshot | License | Use in this project |
|---|---|---|---|
| [gutocarollo/guto-skills](https://github.com/gutocarollo/guto-skills) | `6e8f0c7840cc0919e4ffb76bd250f039747e2b34` | MIT | behavioral and contract reference; no source file copied |
| [gutocarollo/orions-belt](https://github.com/gutocarollo/orions-belt) | `4b1ee8a8a6a6c7fb2e5916640bbae191349a3558` | CC-BY-SA-4.0 | audited behavioral reference; no source copied into the MIT core |

Because Orion's Belt was used as evidence and not copied, its CC BY-SA source is
not redistributed as part of the MIT core. Any future vendoring or adaptation of
copyrightable Orion material must be isolated, attributed and licensed under its
applicable terms rather than silently relabeled MIT.

## Documentation and design references

The following materials informed architecture and documentation. Links are
citations, not bundled source or dependencies:

- [Something Big — The Gauntlet Loop](https://somethingbig.ai/gauntlet-loop)
- [The Prompt Index — Objective, Metric, Boundary](https://www.thepromptindex.com/ai-loop-engineering-gauntlet-loop-guide.html#three-elements)
- [OpenAI — Unrolling the Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop/)
- [OpenAI — Codex subagents](https://developers.openai.com/codex/subagents)
- [OpenAI — Package your plugin](https://developers.openai.com/plugins/build/plugins)
- [OpenAI — Codex hooks](https://learn.chatgpt.com/docs/hooks)
- [Anthropic — Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps)
- [Anthropic — Multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system)
- [Anthropic — Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)
- [Hindsight — Recall vs reflect](https://hindsight.vectorize.io/blog/2026/07/24/recall-vs-reflect)

Product and project names remain the property of their respective owners. This
file is an attribution inventory, not a grant of rights beyond each linked
license.
