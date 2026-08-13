from __future__ import annotations

import hashlib
from pathlib import Path

from gauntlet_guto.adapters.guto import GutoAdapter, PHASES


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_r_loop_001_adapter_discovers_but_never_modifies_external_skills(
    tmp_path: Path,
) -> None:
    skills = tmp_path / "external-skills"
    paths: dict[str, Path] = {}
    for phase in PHASES:
        path = skills / phase / "SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_text(f"---\nname: {phase}\n---\n# {phase}\n")
        paths[phase] = path
    before = {name: _digest(path) for name, path in paths.items()}

    adapter = GutoAdapter.discover((skills,))

    assert all(adapter.capabilities[name].available for name in PHASES)
    assert adapter.execution_name("definition") == "guto-plan"
    assert adapter.execution_name("work") == "guto-build"
    assert adapter.execution_name("verify") == "guto-verify"
    assert (
        adapter.execution_name(
            "review", low_risk=True, hard_evidence_green=True
        )
        is None
    )
    assert {name: _digest(path) for name, path in paths.items()} == before


def test_adapter_source_has_no_write_or_model_api() -> None:
    source = Path("src/gauntlet_guto/adapters/guto.py").read_text().lower()

    for token in ("write_text", "write_bytes", "openai", "anthropic", "subprocess"):
        assert token not in source
