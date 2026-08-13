from __future__ import annotations

import importlib.metadata
import json
from pathlib import Path
import tomllib

import gauntlet_guto


ROOT = Path(__file__).parents[2]
FORBIDDEN_CORE_DEPENDENCIES = {
    "anthropic",
    "openai",
    "openai-agents",
    "agents",
}


def test_f_sca_001_package_is_importable() -> None:
    assert gauntlet_guto.__version__ == "0.1.0"
    assert importlib.metadata.version("gauntlet-guto") == "0.1.0"


def test_q_sca_001_metadata_and_provenance_are_valid() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    provenance = json.loads((ROOT / "PROVENANCE.json").read_text())

    assert metadata["project"]["requires-python"] == ">=3.11"
    assert metadata["project"]["license"] == "MIT"
    assert metadata["project"]["readme"] == "README.md"
    assert provenance["project"]["license"] == "MIT"
    assert {item["name"] for item in provenance["components"]} == {
        "gauntlet-guto core",
        "guto-skills",
        "orions-belt",
    }
    assert all(item["copied_files"] == [] for item in provenance["components"])


def test_r_sca_001_core_has_no_model_sdk_dependency() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text())
    dependencies = {
        dependency.split("[", 1)[0].split("=", 1)[0].split("<", 1)[0].lower()
        for dependency in metadata["project"]["dependencies"]
    }

    assert dependencies.isdisjoint(FORBIDDEN_CORE_DEPENDENCIES)
    ignored = (ROOT / ".gitignore").read_text()
    assert ".gauntlet/" in ignored
    assert "artifacts/" in ignored
    assert ".env" in ignored
