from __future__ import annotations

from gauntlet_guto.contracts import (
    DEFAULT_BUDGET_SECONDS,
    Boundaries,
    Criterion,
    ProofContract,
    RunContract,
)


def _criterion(criterion_id: str, command: str) -> Criterion:
    return Criterion(
        id=criterion_id,
        statement=f"Prove {criterion_id}",
        proof_contract=ProofContract(
            proof_type="command",
            procedure=command,
            success_condition="exit code is zero",
        ),
    )


def test_q_def_001_canonical_json_hashes_semantically_equal_contracts_identically() -> None:
    first = RunContract(
        run_id="run-alpha",
        session_id="session-one",
        request_verbatim="Keep  every byte\nexactly as requested.",
        objective="Persist an approved contract",
        criteria=(
            _criterion("criterion-b", "pytest -q tests/b.py"),
            _criterion("criterion-a", "pytest -q tests/a.py"),
        ),
        boundaries=Boundaries(
            in_scope=("state", "contracts"),
            out_of_scope=("model APIs", "graph engines"),
            constraints=("stdlib only", "no singleton"),
        ),
    )
    second = RunContract(
        run_id="run-alpha",
        session_id="session-one",
        request_verbatim="Keep  every byte\nexactly as requested.",
        objective="Persist an approved contract",
        criteria=(
            _criterion("criterion-a", "pytest -q tests/a.py"),
            _criterion("criterion-b", "pytest -q tests/b.py"),
        ),
        boundaries=Boundaries(
            in_scope=("contracts", "state"),
            out_of_scope=("graph engines", "model APIs"),
            constraints=("no singleton", "stdlib only"),
        ),
    )

    assert first.contract_hash == second.contract_hash
    assert first.canonical_json() == second.canonical_json()
    assert first.budget_seconds == DEFAULT_BUDGET_SECONDS == 7_200
    assert first.version == 1
    assert first.request_verbatim == "Keep  every byte\nexactly as requested."


def test_q_def_001_contract_round_trip_preserves_hash_and_proof_contracts() -> None:
    contract = RunContract(
        run_id="run-round-trip",
        session_id="session-one",
        request_verbatim="Original request, verbatim.",
        objective="Round-trip without semantic drift",
        criteria=(_criterion("criterion-a", "python -m pytest"),),
        boundaries=Boundaries(out_of_scope=("network",)),
        version=3,
    )

    restored = RunContract.from_json(contract.canonical_json())

    assert restored == contract
    assert restored.contract_hash == contract.contract_hash
    assert restored.criteria[0].proof_contract.proof_type == "command"

