from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).parents[2]
REQUIRED_METRICS = {
    "wall_time_seconds",
    "tool_calls",
    "agent_turns",
    "spawns",
    "resumes",
    "max_width",
    "max_depth",
    "context_bytes",
    "criteria_delta",
    "stop_reason",
    "billing_tokens",
}


def test_q_ben_001_raw_benchmark_has_provenance_denominator_and_honest_scope(
    tmp_path: Path,
) -> None:
    artifact = tmp_path / "smoke.json"
    completed = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "run_benchmarks.py"),
            "--suite",
            "smoke",
            "--output",
            str(artifact),
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )

    receipt = json.loads(completed.stdout)
    report = json.loads(artifact.read_text(encoding="utf-8"))

    assert receipt["artifact"] == str(artifact)
    assert report["schema_version"] == "1.0"
    assert report["benchmark_version"] == "1.0.0"
    assert report["measurement_scope"] == "deterministic-core-proxy"
    assert report["timestamp_utc"].endswith("Z")
    assert re.fullmatch(r"[0-9a-f]{40}", report["source_revision"])
    assert report["environment"]["python_version"]
    assert report["environment"]["gauntlet_guto_version"]
    assert report["environment"]["provider_model_calls"] is False
    assert report["environment"]["external_network_calls"] is False

    runs = report["runs"]
    denominator = report["denominator"]
    assert denominator == {
        "unit": "scenario_variant_run",
        "count": len(runs),
        "paired_ablations": 3,
        "variants_per_pair": 2,
        "repetitions_per_variant": 1,
        "criteria_observations": 8,
    }
    assert len(runs) == 6
    assert set(report["quality_signatures"]) == {
        run["run_id"] for run in runs
    }
    for run in runs:
        assert set(run["metrics"]) == REQUIRED_METRICS
        assert run["metrics"]["wall_time_seconds"] >= 0
        assert run["metrics"]["billing_tokens"] is None
        assert run["metrics"]["criteria_delta"] == run["quality_basis"][
            "criteria_passed"
        ]
        assert report["quality_signatures"][run["run_id"]] == run[
            "quality_signature"
        ]

    assert {pair["pair_id"] for pair in report["paired_ablations"]} == {
        "critic",
        "fanout",
        "memory",
    }
    for pair in report["paired_ablations"]:
        assert pair["quality_comparison"]["equal"] is True
        assert pair["quality_comparison"]["treatment_equal_or_better"] is True
        assert pair["superiority_claim_allowed"] is False
        assert pair["inference"].startswith("INFERENCE_ONLY:")

    assert report["billing_tokens"] is None
    assert report["billing_tokens_observed"] is False
    assert report["quality_gate"]["passed_for_superiority_claim"] is False
    assert report["superiority_claim_allowed"] is False
