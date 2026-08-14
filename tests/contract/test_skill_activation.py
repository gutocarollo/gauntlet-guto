from __future__ import annotations

import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SKILL_PATH = ROOT / "skills/gauntlet-guto/SKILL.md"
DEFINITION_PATH = ROOT / "skills/gauntlet-guto/references/definition.md"
PHASE_ROUTING_PATH = ROOT / "skills/gauntlet-guto/references/phase-routing.md"
OPENAI_METADATA_PATH = ROOT / "skills/gauntlet-guto/agents/openai.yaml"
PLUGIN_MANIFEST_PATH = ROOT / ".codex-plugin/plugin.json"
MARKETPLACE_PATH = ROOT / ".agents/plugins/marketplace.json"


def _read(path: Path) -> str:
    assert path.is_file(), f"required T06 artifact is missing: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def test_f_skl_001_explicit_activation_reaches_plan_ready_then_exact_hash_approval() -> None:
    skill = _read(SKILL_PATH)
    definition = _read(DEFINITION_PATH)
    metadata = _read(OPENAI_METADATA_PATH)

    frontmatter = skill.split("---", 2)[1]
    assert re.search(r"(?m)^name:\s*gauntlet-guto\s*$", frontmatter)
    assert "$gauntlet-guto" in frontmatter
    assert "allow_implicit_invocation: false" in metadata
    assert 'default_prompt: "Use $gauntlet-guto ' in metadata

    explicit_prompt = "Use $gauntlet-guto to define and execute this task."
    ordinary_prompt = "Please fix this small failing unit test."
    assert "$gauntlet-guto" in explicit_prompt
    assert "$gauntlet-guto" not in ordinary_prompt

    assert "PLAN_READY" in skill
    assert "PLAN_READY" in definition
    assert "status remains `DRAFT`" in definition
    assert "status is `ACTIVE`" in definition
    assert "exact current `contract_hash`" in definition
    assert "approve <run-id> --hash <contract-hash>" in definition
    assert "without intermediate human gates" in definition


def test_q_skl_001_skill_is_small_and_defers_definition_detail() -> None:
    skill = _read(SKILL_PATH)
    manifest = json.loads(_read(PLUGIN_MANIFEST_PATH))
    marketplace = json.loads(_read(MARKETPLACE_PATH))

    assert len(skill.encode("utf-8")) <= 3_000
    assert len(skill.splitlines()) <= 70
    assert "[Definition and approval](references/definition.md)" in skill

    assert set(manifest) == {
        "name",
        "version",
        "description",
        "author",
        "repository",
        "license",
        "skills",
    }
    assert manifest["name"] == "gauntlet-guto"
    assert manifest["version"] == "0.1.0"
    assert manifest["skills"] == "./skills/"
    assert manifest["author"] == {"name": "Augusto Carollo"}
    assert manifest["repository"] == "https://github.com/gutocarollo/gauntlet-guto"
    assert manifest["license"] == "MIT"

    assert marketplace == {
        "name": "gauntlet-guto",
        "interface": {"displayName": "Gauntlet Guto"},
        "plugins": [
            {
                "name": "gauntlet-guto",
                "source": {"source": "local", "path": "./"},
                "policy": {
                    "installation": "AVAILABLE",
                    "authentication": "ON_USE",
                },
                "category": "Developer Tools",
            }
        ],
    }


def test_r_skl_001_package_has_no_global_or_unsupported_orchestration() -> None:
    manifest = json.loads(_read(PLUGIN_MANIFEST_PATH))
    corpus = "\n".join(
        (
            _read(SKILL_PATH),
            _read(DEFINITION_PATH),
            _read(OPENAI_METADATA_PATH),
            _read(PLUGIN_MANIFEST_PATH),
            _read(MARKETPLACE_PATH),
        )
    ).casefold()

    forbidden = {
        "mandatory council": r"\bcouncil\b",
        "fixed review rounds": r"\breview[-_ ]?rounds?\b",
        "universal Stop handler": r'"stop"\s*:|universal\s+stop|stop\s+universal',
        "Claude routing": r"\bclaude\b|\banthropic\b",
        "model API routing": r"openai_api_key|\bapi[-_ ]?routing\b|responses api|agents sdk",
        "automatic activation": r"\bauto[-_ ]?(?:activation|trigger)\b",
    }
    violations = [name for name, pattern in forbidden.items() if re.search(pattern, corpus)]
    assert not violations, f"unsupported orchestration leaked into T06: {violations}"

    assert "hooks" not in manifest
    assert "mcpServers" not in manifest
    assert "apps" not in manifest
    assert not (ROOT / ".codex-plugin/hooks.json").exists()
    plugin_hooks = ROOT / "hooks/hooks.json"
    if plugin_hooks.exists():
        hooks = json.loads(plugin_hooks.read_text(encoding="utf-8")).get("hooks", {})
        assert "Stop" not in hooks


def test_f_skl_002_three_cycles_invoke_composable_skills_instead_of_stopping_at_edges() -> None:
    skill = _read(SKILL_PATH)
    routing = _read(PHASE_ROUTING_PATH)
    corpus = f"{skill}\n{routing}".casefold()

    assert "idea-refine ↔ interview-me/clarification-plan" in corpus
    assert "clarification-plan ↔ planning-and-task-breakdown" in corpus
    assert "guto-build → guto-verify → guto-review" in corpus
    assert "invoke the selected skill now" in corpus
    assert "do not merely suggest" in corpus
    assert "never invokes them" not in corpus
    assert "fixed review rounds" not in corpus
