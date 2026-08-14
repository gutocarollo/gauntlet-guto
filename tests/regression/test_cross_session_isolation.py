from __future__ import annotations

from pathlib import Path

from gauntlet_guto.contracts import (
    Criterion,
    ProofContract,
    RunContract,
    RunStatus,
)
from gauntlet_guto.hook_runtime import (
    activate_session,
    handle_precompact,
    handle_session_start,
    handle_user_prompt,
)
from gauntlet_guto.store import RunStore


def _active(repo: Path) -> RunStore:
    store = RunStore(repo / ".gauntlet" / "runs")
    contract = RunContract(
        run_id="gauntlet-run",
        session_id="definition-session",
        request_verbatim="Gauntlet request",
        objective="Keep only the matching Gauntlet run active.",
        criteria=(
            Criterion(
                "proof",
                "Isolation is proved.",
                ProofContract("command", "pytest", "exit code 0"),
            ),
        ),
    )
    store.create_draft(contract)
    store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    return store


def test_r_hok_001_foreign_tengwar_marathon_cannot_capture_or_block(tmp_path: Path) -> None:
    gauntlet_repo = tmp_path / "gauntlet-guto"
    gauntlet_repo.mkdir()
    store = _active(gauntlet_repo)
    activate_session(
        gauntlet_repo,
        run_id="gauntlet-run",
        active_session_id="gauntlet-session",
        repository_identity="gutocarollo/gauntlet-guto",
    )

    tengwar = tmp_path / "tengwar"
    foreign_run = tengwar / ".harness" / "runs" / "guide-visual-corrections-round2"
    foreign_run.mkdir(parents=True)
    (tengwar / ".harness" / "runs" / "ACTIVE").write_text(
        "guide-visual-corrections-round2\n"
    )
    (foreign_run / "RUN.md").write_text("next: open Browser and prove Inbox\n")
    foreign_before = {
        path.relative_to(tengwar): path.read_bytes()
        for path in tengwar.rglob("*")
        if path.is_file()
    }
    gauntlet_before = {
        path.relative_to(gauntlet_repo): path.read_bytes()
        for path in gauntlet_repo.rglob("*")
        if path.is_file()
    }

    event = {
        "session_id": "tengwar-session",
        "cwd": str(tengwar),
        "hook_event_name": "UserPromptSubmit",
        "prompt": "Continue the visual Marathon.",
    }
    assert handle_user_prompt(event) is None
    assert handle_precompact({**event, "hook_event_name": "PreCompact"}) is False
    assert (
        handle_session_start(
            {**event, "hook_event_name": "SessionStart", "source": "resume"}
        )
        is None
    )
    assert {
        path.relative_to(tengwar): path.read_bytes()
        for path in tengwar.rglob("*")
        if path.is_file()
    } == foreign_before
    assert {
        path.relative_to(gauntlet_repo): path.read_bytes()
        for path in gauntlet_repo.rglob("*")
        if path.is_file()
    } == gauntlet_before
    assert (store.run_dir("gauntlet-run") / "capsule.json").is_file()


def test_binding_in_one_repo_is_not_visible_from_another_repo(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    first.mkdir()
    second.mkdir()
    _active(first)
    activate_session(
        first,
        run_id="gauntlet-run",
        active_session_id="shared-session-name",
        repository_identity="owner/first",
    )

    assert (
        handle_session_start(
            {
                "session_id": "shared-session-name",
                "cwd": str(second),
                "hook_event_name": "SessionStart",
                "source": "startup",
            }
        )
        is None
    )
