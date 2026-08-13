from __future__ import annotations

import json
from pathlib import Path

from gauntlet_guto.binding import RunBinding
from gauntlet_guto.capsule import hydrate
from gauntlet_guto.contracts import canonical_json


def test_r_ctx_001_foreign_tengwar_marathon_is_not_injected(tmp_path: Path) -> None:
    foreign = RunBinding(
        "gutocarollo/tengwar",
        "guide-visual-corrections-round2",
        "another-session",
    )
    expected = RunBinding(
        "gutocarollo/gauntlet-guto",
        "gauntlet-guto-v1",
        "this-session",
    )
    capsule_path = tmp_path / "foreign.json"
    capsule_path.write_text(
        canonical_json(
            {
                "binding": foreign.to_dict(),
                "contract_hash": "a" * 64,
                "contract_version": 1,
                "objective": "Fix Tengwar UI",
                "status": "ACTIVE",
                "criteria": [],
                "decisions": [],
                "evidence_refs": [],
                "gaps": ["UTC", "Inbox"],
                "next_action": "open the browser",
                "artifact_refs": [],
            }
        )
        + "\n"
    )
    before = capsule_path.read_bytes()

    assert hydrate(capsule_path, expected) is None
    assert capsule_path.read_bytes() == before


def test_binding_lookup_requires_an_explicit_path_and_identity() -> None:
    source = Path("src/gauntlet_guto/capsule.py").read_text().lower()

    assert "most recent" not in source
    assert "glob(" not in source
    assert "rglob(" not in source
