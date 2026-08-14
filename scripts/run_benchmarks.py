#!/usr/bin/env python3
"""Run honest, deterministic-core proxy benchmarks for Gauntlet-Guto.

The smoke suite exercises real scheduling, critic-dispatch, agent-registry, and
optional-memory policies.  It deliberately makes no provider/model request and
therefore cannot observe subscription billing or establish product superiority.
"""

from __future__ import annotations

import argparse
import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
from typing import Any, Callable, TypeVar


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from gauntlet_guto.agents.registry import AgentRegistry, DispatchAction  # noqa: E402
from gauntlet_guto.config import MemoryConfig  # noqa: E402
from gauntlet_guto.critic import (  # noqa: E402
    CriticCoordinator,
    CriticRequest,
    CriticTrigger,
)
from gauntlet_guto.independence import IndependenceClaim  # noqa: E402
from gauntlet_guto.memory.contracts import MemoryQuery, RecallStatus  # noqa: E402
from gauntlet_guto.memory.facade import MemoryFacade  # noqa: E402
from gauntlet_guto.memory.null import NullMemory  # noqa: E402
from gauntlet_guto.packages import WorkPackage  # noqa: E402
from gauntlet_guto.scheduler import Action, choose_next  # noqa: E402


SCHEMA_VERSION = "1.0"
RUNNER_VERSION = "1.0.0"
MEASUREMENT_SCOPE = "deterministic-core-proxy"
STOP_REASON = "SATISFIED"
T = TypeVar("T")


@dataclass(slots=True)
class Meter:
    """Counters observable inside this runner, never provider billing data."""

    tool_calls: int = 0
    agent_turns: int = 0
    spawns: int = 0
    resumes: int = 0
    max_width: int = 1
    max_depth: int = 0
    context_bytes: int = 0
    criteria_delta: int = 0

    def core_call(self, function: Callable[..., T], /, *args: Any, **kwargs: Any) -> T:
        self.tool_calls += 1
        return function(*args, **kwargs)


@dataclass(frozen=True, slots=True)
class ScenarioResult:
    meter: Meter
    criteria: tuple[str, ...]


class FixtureMemoryTransport:
    """In-process fixture transport; it performs no socket or provider request."""

    def __init__(self) -> None:
        self.calls = 0

    async def recall(self, **_: object) -> object:
        self.calls += 1
        return {
            "memories": [
                {
                    "id": "benchmark-memory-1",
                    "text": "A previous deterministic check passed for criterion-memory.",
                    "metadata": {
                        "artifact_sha": "1" * 64,
                        "evidence_refs": ["benchmark://criterion-memory/pass"],
                    },
                    "occurred_at": "2026-08-13T00:00:00Z",
                }
            ]
        }


def _json_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")


def _quality_basis(criteria: tuple[str, ...]) -> dict[str, object]:
    return {
        "kind": "constructed_structural_fixture_invariant",
        "criteria": {criterion_id: "PASS" for criterion_id in sorted(criteria)},
        "criteria_denominator": len(criteria),
        "criteria_passed": len(criteria),
        "stop_reason": STOP_REASON,
    }


def _quality_signature(basis: dict[str, object]) -> str:
    return hashlib.sha256(_json_bytes(basis)).hexdigest()


def _package(package_id: str, criterion_id: str, path: str) -> WorkPackage:
    return WorkPackage(
        id=package_id,
        goal=f"produce deterministic evidence for {criterion_id}",
        acceptance_ids=(criterion_id,),
        owned_resources=(path,),
        estimated_seconds=10,
    )


def _critic_scenario(*, enabled: bool) -> ScenarioResult:
    meter = Meter()
    package = _package("package-critic", "criterion-critic", "src/critic.py")
    meter.context_bytes += len(
        _json_bytes({"package_id": package.id, "criteria": package.acceptance_ids})
    )
    schedule = meter.core_call(
        choose_next,
        [package],
        remaining_seconds=600,
    )
    if schedule.action is not Action.DIRECT:
        raise RuntimeError(f"unexpected critic baseline action: {schedule.action}")

    registry = AgentRegistry()
    coordinator = CriticCoordinator(registry)
    triggers = (CriticTrigger.JUDGMENT,) if enabled else ()
    request = CriticRequest(
        run_id="benchmark-run",
        session_id="benchmark-session",
        scope_key="criterion-critic",
        objective_key="benchmark-objective-v1",
        rubric_key="benchmark-rubric-v1",
        criterion_ids=("criterion-critic",),
        evidence_refs=("benchmark://criterion-critic/pass",),
        input_revision="benchmark-revision-1",
        triggers=triggers,
        finding_set=("benchmark-finding-set",),
    )
    decision = meter.core_call(coordinator.plan, request)
    if enabled:
        if decision.action is not DispatchAction.SPAWN or decision.capsule is None:
            raise RuntimeError("critic trigger did not produce a bounded SPAWN decision")
        registry.register_spawn(
            "benchmark-critic-agent",
            decision.capsule,
            now="2026-08-13T00:00:00Z",
        )
        meter.spawns += 1
        meter.max_depth = 1
        meter.context_bytes += len(decision.capsule.canonical_json().encode("utf-8"))

        revised_request = CriticRequest(
            run_id=request.run_id,
            session_id=request.session_id,
            scope_key=request.scope_key,
            objective_key=request.objective_key,
            rubric_key=request.rubric_key,
            criterion_ids=request.criterion_ids,
            evidence_refs=("benchmark://criterion-critic/revised-pass",),
            input_revision="benchmark-revision-2",
            triggers=request.triggers,
            finding_set=request.finding_set,
        )
        resumed = meter.core_call(coordinator.plan, revised_request)
        if resumed.action is not DispatchAction.RESUME:
            raise RuntimeError("compatible critic was not reused")
        meter.resumes += 1
        if resumed.capsule is not None:
            meter.context_bytes += len(resumed.capsule.canonical_json().encode("utf-8"))
    elif decision.action is not DispatchAction.DIRECT:
        raise RuntimeError("disabled critic changed the direct baseline")

    meter.criteria_delta = 1
    return ScenarioResult(meter=meter, criteria=("criterion-critic",))


def _fanout_scenario(*, enabled: bool) -> ScenarioResult:
    meter = Meter()
    packages = (
        _package("package-a", "criterion-a", "src/a.py"),
        _package("package-b", "criterion-b", "src/b.py"),
    )
    meter.context_bytes = len(
        _json_bytes(
            [
                {
                    "package_id": package.id,
                    "criteria": package.acceptance_ids,
                    "ownership": package.owned_resources,
                }
                for package in packages
            ]
        )
    )

    if not enabled:
        for package in packages:
            decision = meter.core_call(
                choose_next,
                [package],
                remaining_seconds=600,
                available_slots=2,
            )
            if decision.action is not Action.DIRECT:
                raise RuntimeError(f"solo fan-out control was not DIRECT: {decision.action}")
    else:
        claims = {
            "package-a": IndependenceClaim(
                package_id="package-a",
                write_paths=("src/a.py",),
                exclusive_resources=(),
                state_keys=("state-a",),
                decision_keys=("decision-a",),
                artifact_refs=("benchmark://criterion-a/pass",),
                return_schema=("criterion_id", "status", "evidence_ref"),
                expected_wall_time_savings_seconds=5,
            ),
            "package-b": IndependenceClaim(
                package_id="package-b",
                write_paths=("src/b.py",),
                exclusive_resources=(),
                state_keys=("state-b",),
                decision_keys=("decision-b",),
                artifact_refs=("benchmark://criterion-b/pass",),
                return_schema=("criterion_id", "status", "evidence_ref"),
                expected_wall_time_savings_seconds=5,
            ),
        }
        decision = meter.core_call(
            choose_next,
            packages,
            remaining_seconds=600,
            available_slots=2,
            fanout_claims=claims,
        )
        if decision.action is not Action.SPAWN or decision.package_ids != (
            "package-a",
            "package-b",
        ):
            raise RuntimeError("independent packages did not produce bounded fan-out")
        meter.spawns = len(decision.package_ids)
        meter.max_width = len(decision.package_ids)
        meter.max_depth = 1

    meter.criteria_delta = 2
    return ScenarioResult(meter=meter, criteria=("criterion-a", "criterion-b"))


def _memory_scenario(*, enabled: bool) -> ScenarioResult:
    meter = Meter()
    query = MemoryQuery(
        repository_identity="gutocarollo/gauntlet-guto",
        run_id="benchmark-run",
        criterion_id="criterion-memory",
        text="Which proven attempt is relevant to criterion-memory?",
        max_tokens=256,
    )
    if not enabled:
        outcome = meter.core_call(asyncio.run, NullMemory().recall(query))
        if outcome.status is not RecallStatus.DISABLED:
            raise RuntimeError("null memory did not preserve the disabled baseline")
    else:
        transport = FixtureMemoryTransport()
        facade = MemoryFacade(
            MemoryConfig(enabled=True, recall_timeout_ms=100, recall_max_tokens=256),
            transport=transport,
        )
        outcome = meter.core_call(asyncio.run, facade.recall(query))
        if outcome.status is not RecallStatus.AVAILABLE or transport.calls != 1:
            raise RuntimeError("fixture memory recall did not complete exactly once")
        meter.context_bytes = sum(
            len(hint.text.encode("utf-8")) for hint in outcome.hints
        )

    meter.criteria_delta = 1
    return ScenarioResult(meter=meter, criteria=("criterion-memory",))


def _measure(
    *,
    run_id: str,
    pair_id: str,
    variant: str,
    scenario: Callable[[], ScenarioResult],
) -> dict[str, object]:
    started = time.perf_counter_ns()
    result = scenario()
    wall_time_seconds = (time.perf_counter_ns() - started) / 1_000_000_000
    basis = _quality_basis(result.criteria)
    signature = _quality_signature(basis)
    metrics: dict[str, object] = {
        "wall_time_seconds": wall_time_seconds,
        "tool_calls": result.meter.tool_calls,
        "agent_turns": result.meter.agent_turns,
        "spawns": result.meter.spawns,
        "resumes": result.meter.resumes,
        "max_width": result.meter.max_width,
        "max_depth": result.meter.max_depth,
        "context_bytes": result.meter.context_bytes,
        "criteria_delta": result.meter.criteria_delta,
        "stop_reason": STOP_REASON,
        "billing_tokens": None,
    }
    return {
        "run_id": run_id,
        "pair_id": pair_id,
        "variant": variant,
        "metrics": metrics,
        "quality_basis": basis,
        "quality_signature": signature,
    }


def _git_output(*args: str) -> str | None:
    try:
        result = subprocess.run(
            ("git", *args),
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (FileNotFoundError, subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None
    return result.stdout.strip()


def _package_version() -> str:
    try:
        return metadata.version("gauntlet-guto")
    except metadata.PackageNotFoundError:
        from gauntlet_guto import __version__

        return __version__


def _environment() -> dict[str, object]:
    return {
        "benchmark_runner_version": RUNNER_VERSION,
        "gauntlet_guto_version": _package_version(),
        "python_implementation": platform.python_implementation(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine() or "unknown",
        "operating_system": platform.system() or "unknown",
        "provider_model_calls": False,
        "external_network_calls": False,
        "fixture_memory_transport": True,
    }


def _metric_delta(
    control: dict[str, object], treatment: dict[str, object]
) -> dict[str, int | float]:
    numeric_fields = (
        "wall_time_seconds",
        "tool_calls",
        "agent_turns",
        "spawns",
        "resumes",
        "max_width",
        "max_depth",
        "context_bytes",
        "criteria_delta",
    )
    control_metrics = control["metrics"]
    treatment_metrics = treatment["metrics"]
    assert isinstance(control_metrics, dict)
    assert isinstance(treatment_metrics, dict)
    return {
        field: treatment_metrics[field] - control_metrics[field]  # type: ignore[operator]
        for field in numeric_fields
    }


def build_smoke_report() -> dict[str, object]:
    specifications: tuple[
        tuple[str, Callable[[], ScenarioResult], Callable[[], ScenarioResult]], ...
    ] = (
        (
            "critic",
            lambda: _critic_scenario(enabled=False),
            lambda: _critic_scenario(enabled=True),
        ),
        (
            "fanout",
            lambda: _fanout_scenario(enabled=False),
            lambda: _fanout_scenario(enabled=True),
        ),
        (
            "memory",
            lambda: _memory_scenario(enabled=False),
            lambda: _memory_scenario(enabled=True),
        ),
    )
    runs: list[dict[str, object]] = []
    pairs: list[dict[str, object]] = []
    signatures: dict[str, str] = {}
    for pair_id, control_scenario, treatment_scenario in specifications:
        control = _measure(
            run_id=f"{pair_id}-control",
            pair_id=pair_id,
            variant="solo-control",
            scenario=control_scenario,
        )
        treatment = _measure(
            run_id=f"{pair_id}-treatment",
            pair_id=pair_id,
            variant=f"with-{pair_id}",
            scenario=treatment_scenario,
        )
        runs.extend((control, treatment))
        control_signature = str(control["quality_signature"])
        treatment_signature = str(treatment["quality_signature"])
        signatures[str(control["run_id"])] = control_signature
        signatures[str(treatment["run_id"])] = treatment_signature
        pairs.append(
            {
                "pair_id": pair_id,
                "control_run_id": control["run_id"],
                "treatment_run_id": treatment["run_id"],
                "observed_metric_delta_treatment_minus_control": _metric_delta(
                    control, treatment
                ),
                "quality_comparison": {
                    "basis": "constructed_structural_fixture_invariant",
                    "control_signature": control_signature,
                    "treatment_signature": treatment_signature,
                    "equal": control_signature == treatment_signature,
                    "treatment_equal_or_better": control_signature
                    == treatment_signature,
                },
                "superiority_claim_allowed": False,
                "inference": (
                    "INFERENCE_ONLY: signatures compare constructed structural fixture "
                    "invariants, not verifier- or model-measured quality; one deterministic "
                    "proxy observation cannot establish subscription cost, model quality, "
                    "or wall-time superiority."
                ),
            }
        )

    revision = _git_output("rev-parse", "HEAD") or "unavailable"
    dirty_output = _git_output("status", "--porcelain")
    return {
        "schema_version": SCHEMA_VERSION,
        "benchmark_version": RUNNER_VERSION,
        "suite": "smoke",
        "source_revision": revision,
        "source_dirty": None if dirty_output is None else bool(dirty_output),
        "timestamp_utc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "environment": _environment(),
        "measurement_scope": MEASUREMENT_SCOPE,
        "denominator": {
            "unit": "scenario_variant_run",
            "count": len(runs),
            "paired_ablations": len(pairs),
            "variants_per_pair": 2,
            "repetitions_per_variant": 1,
            "criteria_observations": sum(
                int(run["quality_basis"]["criteria_denominator"])  # type: ignore[index]
                for run in runs
            ),
        },
        "metric_definitions": {
            "wall_time_seconds": "perf_counter duration of one in-process variant",
            "tool_calls": "instrumented core-policy or optional-memory invocations in this runner",
            "agent_turns": "model-backed agent turns actually executed; always zero in this suite",
            "spawns": "SPAWN decisions materialized in registry or benchmark dispatch bookkeeping",
            "resumes": "compatible RESUME decisions observed from the core registry policy",
            "max_width": "maximum package width selected by the core scheduling policy",
            "max_depth": "maximum registry/dispatch depth represented by the scenario",
            "context_bytes": "UTF-8 bytes of bounded inputs or returned hints counted by the scenario",
            "criteria_delta": "fixture-declared criterion observations moved from pending to PASS",
            "stop_reason": "terminal reason after applying the deterministic fixture evidence",
            "billing_tokens": "provider billing tokens; null because the subscription does not expose them here",
        },
        "billing_tokens": None,
        "billing_tokens_observed": False,
        "quality_signatures": signatures,
        "runs": runs,
        "paired_ablations": pairs,
        "quality_gate": {
            "basis": "constructed_structural_fixture_invariant",
            "requires_equal_or_better_quality": True,
            "requires_repeated_product_measurement": True,
            "passed_for_superiority_claim": False,
        },
        "superiority_claim_allowed": False,
    }


def _write_report(path: Path, report: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.replace(temporary, path)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", choices=("smoke",), default="smoke")
    parser.add_argument(
        "--output",
        type=Path,
        help="raw JSON destination (default: artifacts/benchmarks/<suite>.json)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = _parser().parse_args(argv)
    if arguments.suite != "smoke":  # pragma: no cover - argparse guards this
        raise ValueError(f"unsupported suite: {arguments.suite}")
    output = arguments.output or ROOT / "artifacts" / "benchmarks" / "smoke.json"
    if not output.is_absolute():
        output = (Path.cwd() / output).resolve()
    report = build_smoke_report()
    _write_report(output, report)
    print(
        json.dumps(
            {
                "artifact": str(output),
                "runs": report["denominator"]["count"],  # type: ignore[index]
                "measurement_scope": report["measurement_scope"],
                "superiority_claim_allowed": report["superiority_claim_allowed"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
