from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from gauntlet_guto.binding import RunBinding
from gauntlet_guto.capsule import ContextCapsule, MAX_CAPSULE_CHARS, compact, hydrate
from gauntlet_guto.contracts import Boundaries, Criterion, ProofContract, RunContract
from gauntlet_guto.request_ledger import RequestLedger, UnsafeLedgerPathError
from gauntlet_guto.store import RunStore


NOW = datetime(2026, 8, 13, 19, 0, tzinfo=timezone.utc)


def _run(tmp_path: Path) -> tuple[RunBinding, RunContract, object]:
    binding = RunBinding("gutocarollo/gauntlet-guto", "run-one", "session-one")
    contract = RunContract(
        run_id=binding.run_id,
        session_id=binding.session_id,
        request_verbatim="Build the approved loop.",
        objective="Finish one bounded criterion",
        criteria=(
            Criterion(
                "criterion-one",
                "The test passes",
                ProofContract("command", "pytest -q", "exit code is zero"),
            ),
        ),
        boundaries=Boundaries(constraints=("do not delete commits",)),
    )
    state = RunStore(tmp_path / "runs", clock=lambda: NOW).create_draft(contract)
    return binding, contract, state


def test_f_ctx_001_compact_and_hydrate_preserve_run_context(tmp_path: Path) -> None:
    binding, contract, state = _run(tmp_path)
    capsule = ContextCapsule.build(
        binding,
        contract,
        state,
        decisions=("explicit activation",),
        evidence_refs=("artifacts/evidence/T01/junit.xml",),
        gaps=("criterion-one",),
        next_action="run criterion-one proof",
        artifact_refs=("tasks/plan.md",),
    )
    path = tmp_path / "capsule.json"

    compact(capsule, path)
    restored = hydrate(path, binding)

    assert restored == capsule
    assert restored is not None
    assert restored.objective == contract.objective
    assert restored.next_action == "run criterion-one proof"
    assert restored.criteria == (("criterion-one", "The test passes"),)


def test_q_ctx_001_capsule_is_deterministic_bounded_and_uses_refs(tmp_path: Path) -> None:
    binding, contract, state = _run(tmp_path)
    first = ContextCapsule.build(
        binding,
        contract,
        state,
        next_action="continue",
        artifact_refs=("artifacts/large-output.log",),
    )
    second = ContextCapsule.build(
        binding,
        contract,
        state,
        next_action="continue",
        artifact_refs=("artifacts/large-output.log",),
    )

    assert first.canonical_json() == second.canonical_json()
    assert first.render() == second.render()
    assert len(first.render()) <= MAX_CAPSULE_CHARS
    assert "artifacts/large-output.log" in first.render()


def test_request_ledger_keeps_first_anchor_and_appends_amendments(tmp_path: Path) -> None:
    binding, _, _ = _run(tmp_path)
    ledger = RequestLedger(tmp_path / "requests")

    first = ledger.capture(binding, "ORIGINAL request\nverbatim")
    second = ledger.capture(binding, "later amendment")

    assert first.kind == "anchor"
    assert second.kind == "amendment"
    assert ledger.anchor(binding) == "ORIGINAL request\nverbatim"
    assert [item.text for item in ledger.records(binding)] == [
        "ORIGINAL request\nverbatim",
        "later amendment",
    ]


def test_request_ledger_derives_latest_compact_decisions_without_losing_raw_text(
    tmp_path: Path,
) -> None:
    binding, _, _ = _run(tmp_path)
    ledger = RequestLedger(tmp_path / "requests")
    ledger.capture(binding, "ORIGINAL request verbatim")
    ledger.capture(binding, "D24 - A.")
    ledger.capture(binding, "D23 — keep commits and avoid a complex Git policy")
    ledger.capture(binding, "D24: C, superseding the earlier choice")

    decisions = ledger.decisions(binding)

    assert [(item.id, item.choice, item.source_seq) for item in decisions] == [
        ("D23", "keep commits and avoid a complex Git policy", 3),
        ("D24", "C, superseding the earlier choice", 4),
    ]
    assert ledger.records(binding)[1].text == "D24 - A."


def test_request_ledger_rejects_symlinked_scope_without_external_mutation(
    tmp_path: Path,
) -> None:
    binding, _, _ = _run(tmp_path)
    root = tmp_path / "requests"
    root.mkdir()
    external = tmp_path / "external-ledger"
    external.mkdir()
    sentinel = external / "sentinel.txt"
    sentinel.write_text("unchanged")
    (root / binding.key).symlink_to(external, target_is_directory=True)
    ledger = RequestLedger(root)

    with pytest.raises(UnsafeLedgerPathError, match="symlink"):
        ledger.capture(binding, "must stay inside the ledger root")
    with pytest.raises(UnsafeLedgerPathError, match="symlink"):
        ledger.anchor(binding)
    with pytest.raises(UnsafeLedgerPathError, match="symlink"):
        ledger.records(binding)

    assert {path.name: path.read_bytes() for path in external.iterdir()} == {
        "sentinel.txt": b"unchanged"
    }


def test_capsule_rejects_large_inline_payload(tmp_path: Path) -> None:
    binding, contract, state = _run(tmp_path)
    capsule = ContextCapsule.build(
        binding,
        contract,
        state,
        decisions=("x" * (MAX_CAPSULE_CHARS + 1),),
        next_action="move detail to an artifact",
    )

    with pytest.raises(ValueError, match="artifact refs"):
        capsule.canonical_json()
