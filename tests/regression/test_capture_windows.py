from __future__ import annotations

from dataclasses import replace
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from gauntlet_guto.binding import RunBinding
from gauntlet_guto.cli import main
from gauntlet_guto.contracts import (
    Boundaries,
    Criterion,
    ProofContract,
    RunContract,
    RunStatus,
)
from gauntlet_guto.hook_runtime import (
    HookBindingError,
    activate_session,
    handle_user_prompt,
    repository_identity_for_root,
    validate_definition_request,
)
from gauntlet_guto.request_ledger import CaptureReceiptStatus, RequestLedger
from gauntlet_guto.store import RunStore


def _event(repo: Path, session_id: str, prompt: str) -> dict[str, str]:
    return {
        "session_id": session_id,
        "cwd": str(repo),
        "hook_event_name": "UserPromptSubmit",
        "prompt": prompt,
    }


def _init_git_repository(repo: Path, *, ignore_gauntlet: bool) -> bytes | None:
    subprocess.run(
        ("git", "init", "--quiet", os.fspath(repo)),
        check=True,
        capture_output=True,
        text=True,
    )
    if not ignore_gauntlet:
        return None
    policy = b"node_modules/\n.gauntlet/\nbuild/\n"
    (repo / ".gitignore").write_bytes(policy)
    return policy


def _definition_file(repo: Path) -> Path:
    path = repo / "definition.json"
    path.write_text(
        json.dumps(
            {
                "objective": "Prove the explicit capture window.",
                "criteria": [
                    {
                        "id": "capture-window",
                        "statement": "Only prompts inside the explicit window persist.",
                        "proof_contract": {
                            "proof_type": "test",
                            "procedure": "run capture-window regressions",
                            "success_condition": "all regressions pass",
                        },
                    }
                ],
                "boundaries": {
                    "in_scope": ["request capture"],
                    "out_of_scope": ["ordinary prompts"],
                    "constraints": ["fail open for prompt delivery"],
                },
            }
        ),
        encoding="utf-8",
    )
    return path


def _run_binding(repo: Path, run_id: str, session_id: str) -> RunBinding:
    return RunBinding(repository_identity_for_root(repo), run_id, session_id)


def _active_run(repo: Path, *, run_id: str, session_id: str) -> RunStore:
    store = RunStore(repo / ".gauntlet" / "runs")
    contract = RunContract(
        run_id=run_id,
        session_id=session_id,
        request_verbatim=f"$gauntlet-guto execute {run_id}",
        objective="Prove run capture windows.",
        criteria=(
            Criterion(
                id="capture-window",
                statement="Only an explicitly active window captures.",
                proof_contract=ProofContract("test", "run tests", "exit code 0"),
            ),
        ),
        boundaries=Boundaries(),
    )
    store.create_draft(contract)
    store.approve_contract(
        run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    return store


def test_git_ignored_namespace_allows_capture_without_editing_policy(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "ignored-repo"
    repo.mkdir()
    original_policy = _init_git_repository(repo, ignore_gauntlet=True)
    request = "$gauntlet-guto keep this private anchor local"

    output = handle_user_prompt(_event(repo, "ignored-session", request))

    assert output is not None
    assert "being captured verbatim" in output["hookSpecificOutput"][
        "additionalContext"
    ]
    assert (repo / ".gitignore").read_bytes() == original_policy
    assert (repo / ".gauntlet").is_dir()
    status = subprocess.run(
        ("git", "-C", os.fspath(repo), "status", "--short", "--", ".gauntlet"),
        check=True,
        capture_output=True,
        text=True,
    )
    assert status.stdout == ""


def test_unignored_git_repository_rejects_hook_and_cli_without_prompt_state(
    tmp_path: Path, capsys
) -> None:
    repo = tmp_path / "unignored-repo"
    repo.mkdir()
    _init_git_repository(repo, ignore_gauntlet=False)
    session_id = "unignored-session"
    secret_request = "$gauntlet-guto private-token-never-persisted"

    output = handle_user_prompt(_event(repo, session_id, secret_request))

    assert output is not None
    assert "No capture window is open" in output["hookSpecificOutput"][
        "additionalContext"
    ]
    assert not (repo / ".gauntlet").exists()

    code = main(
        [
            "--store",
            str(repo / ".gauntlet" / "runs"),
            "start",
            "--run-id",
            "unignored-run",
            "--session-id",
            session_id,
            "--request",
            secret_request,
            "--definition",
            str(_definition_file(repo)),
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert ".gauntlet/ is not Git-ignored" in captured.err
    assert not (repo / ".gauntlet").exists()
    for path in repo.rglob("*"):
        if path.is_file() and ".git" not in path.relative_to(repo).parts:
            assert secret_request.encode("utf-8") not in path.read_bytes()


def test_ordinary_prompt_in_unignored_git_repository_is_zero_io(tmp_path: Path) -> None:
    repo = tmp_path / "ordinary-repo"
    repo.mkdir()
    _init_git_repository(repo, ignore_gauntlet=False)
    before = {
        path.relative_to(repo): path.read_bytes()
        for path in repo.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(repo).parts
    }

    assert (
        handle_user_prompt(
            _event(repo, "ordinary-session", "Explain this function normally.")
        )
        is None
    )

    after = {
        path.relative_to(repo): path.read_bytes()
        for path in repo.rglob("*")
        if path.is_file() and ".git" not in path.relative_to(repo).parts
    }
    assert after == before == {}
    assert not (repo / ".gauntlet").exists()


def test_tracked_gauntlet_path_rejects_capture_even_after_ignore_is_added(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "tracked-state-repo"
    repo.mkdir()
    _init_git_repository(repo, ignore_gauntlet=False)
    state = repo / ".gauntlet"
    state.mkdir()
    sentinel = state / "sentinel.txt"
    sentinel.write_text("existing tracked state", encoding="utf-8")
    subprocess.run(
        ("git", "-C", os.fspath(repo), "add", "--force", ".gauntlet/sentinel.txt"),
        check=True,
        capture_output=True,
        text=True,
    )
    (repo / ".gitignore").write_text(".gauntlet/\n", encoding="utf-8")
    request = "$gauntlet-guto do-not-append-this-private-anchor"

    output = handle_user_prompt(_event(repo, "tracked-session", request))

    assert output is not None
    assert "No capture window is open" in output["hookSpecificOutput"][
        "additionalContext"
    ]
    assert sentinel.read_text(encoding="utf-8") == "existing tracked state"
    assert not (state / "definition-requests").exists()
    assert request.encode("utf-8") not in sentinel.read_bytes()


def test_explicit_definition_window_closes_after_start(tmp_path: Path, capsys) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    session_id = "definition-session"
    request = "$gauntlet-guto define a receipt-bound run"
    amendment = "Keep the capture window explicit."

    assert handle_user_prompt(_event(repo, session_id, request)) is not None
    assert handle_user_prompt(_event(repo, session_id, amendment)) is None
    definition_binding = RunBinding(repo.as_posix(), "definition", session_id)
    definition_ledger = RequestLedger(repo / ".gauntlet" / "definition-requests")
    assert definition_ledger.verify_receipt(
        definition_binding,
        allowed_statuses=frozenset({CaptureReceiptStatus.CAPTURED}),
    ).captured_count == 2

    code = main(
        [
            "--store",
            str(repo / ".gauntlet" / "runs"),
            "start",
            "--run-id",
            "receipt-run",
            "--session-id",
            session_id,
            "--request",
            request,
            "--definition",
            str(_definition_file(repo)),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert definition_ledger.verify_receipt(
        definition_binding,
        allowed_statuses=frozenset({CaptureReceiptStatus.CLOSED}),
    ).captured_count == 2

    assert (
        handle_user_prompt(
            _event(repo, session_id, "Unrelated prompt after CLI start.")
        )
        is None
    )
    assert [record.text for record in definition_ledger.records(definition_binding)] == [
        request,
        amendment,
    ]
    run_binding = _run_binding(repo, "receipt-run", session_id)
    assert [
        record.text
        for record in RequestLedger(repo / ".gauntlet" / "requests").records(
            run_binding
        )
    ] == [request, amendment]


@pytest.mark.parametrize("paused_status", [RunStatus.PARTIAL, RunStatus.STOPPED])
def test_non_active_status_requires_literal_resume_to_reopen_capture(
    tmp_path: Path, paused_status: RunStatus
) -> None:
    repo = tmp_path / paused_status.value.lower()
    repo.mkdir()
    run_id = f"run-{paused_status.value.lower()}"
    definition_session = f"definition-{paused_status.value.lower()}"
    active_session = f"codex-{paused_status.value.lower()}"
    store = _active_run(repo, run_id=run_id, session_id=definition_session)
    activation = activate_session(
        repo,
        run_id=run_id,
        active_session_id=active_session,
        repository_identity=f"test/{run_id}",
    )
    ledger = RequestLedger(repo / ".gauntlet" / "requests")
    before_pause = len(ledger.records(activation.run_binding))

    state = store.load_state(run_id)
    store.save_state(replace(state, status=paused_status))
    assert (
        handle_user_prompt(
            _event(repo, active_session, "This must not cross the paused boundary.")
        )
        is None
    )
    assert len(ledger.records(activation.run_binding)) == before_pause
    assert ledger.receipt(activation.run_binding).status is CaptureReceiptStatus.CLOSED  # type: ignore[union-attr]

    resume_prompt = f"$gauntlet-guto resume {run_id}"
    resumed = handle_user_prompt(_event(repo, active_session, resume_prompt))
    assert resumed is not None
    assert ledger.receipt(activation.run_binding).status is CaptureReceiptStatus.CAPTURED  # type: ignore[union-attr]
    assert ledger.records(activation.run_binding)[-1].text == resume_prompt

    assert (
        handle_user_prompt(
            _event(repo, active_session, "Continue inside the reopened window.")
        )
        is None
    )
    assert ledger.records(activation.run_binding)[-1].text == (
        "Continue inside the reopened window."
    )


def test_hook_capture_failure_does_not_block_prompt_but_start_rejects(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    session_id = "failed-session"
    request = "$gauntlet-guto define despite a write failure"

    original_capture = RequestLedger.capture

    def fail_capture(self, binding, text):  # type: ignore[no-untyped-def]
        raise OSError("simulated inbox write failure")

    monkeypatch.setattr(RequestLedger, "capture", fail_capture)
    output = handle_user_prompt(_event(repo, session_id, request))
    assert output is not None
    assert "No capture window is open" in output["hookSpecificOutput"][
        "additionalContext"
    ]
    definition_binding = RunBinding(repo.as_posix(), "definition", session_id)
    receipt = RequestLedger(
        repo / ".gauntlet" / "definition-requests"
    ).receipt(definition_binding)
    assert receipt is not None
    assert receipt.status is CaptureReceiptStatus.FAILED
    assert receipt.error_code == "OSError"

    monkeypatch.setattr(RequestLedger, "capture", original_capture)
    code = main(
        [
            "--store",
            str(repo / ".gauntlet" / "runs"),
            "start",
            "--run-id",
            "failed-run",
            "--session-id",
            session_id,
            "--request",
            request,
            "--definition",
            str(_definition_file(repo)),
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "capture receipt is failed" in captured.err
    assert not (repo / ".gauntlet" / "runs" / "failed-run").exists()


def test_receipt_inbox_mismatch_is_rejected_before_start(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    session_id = "mismatch-session"
    request = "$gauntlet-guto define a tamper-evident run"
    assert handle_user_prompt(_event(repo, session_id, request)) is not None

    binding = RunBinding(repo.as_posix(), "definition", session_id)
    ledger = RequestLedger(repo / ".gauntlet" / "definition-requests")
    directory = binding.scoped_path(ledger.root)
    with (directory / "inbox.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {"seq": 2, "kind": "amendment", "text": "tampered after receipt"},
                separators=(",", ":"),
            )
            + "\n"
        )

    with pytest.raises(HookBindingError, match="does not match"):
        validate_definition_request(
            repo,
            session_id=session_id,
            request_verbatim=request,
        )


def test_hooked_inbox_without_its_receipt_is_rejected(tmp_path: Path, capsys) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    session_id = "absent-receipt-session"
    request = "$gauntlet-guto define a receipt-required run"
    assert handle_user_prompt(_event(repo, session_id, request)) is not None
    binding = RunBinding(repo.as_posix(), "definition", session_id)
    ledger = RequestLedger(repo / ".gauntlet" / "definition-requests")
    (binding.scoped_path(ledger.root) / "capture-receipt.json").unlink()

    code = main(
        [
            "--store",
            str(repo / ".gauntlet" / "runs"),
            "start",
            "--run-id",
            "absent-receipt-run",
            "--session-id",
            session_id,
            "--request",
            request,
            "--definition",
            str(_definition_file(repo)),
        ]
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "capture receipt is absent" in captured.err
    assert not (repo / ".gauntlet" / "runs" / "absent-receipt-run").exists()


def test_direct_cli_start_without_a_hook_receipt_remains_supported(
    tmp_path: Path, capsys
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    code = main(
        [
            "--store",
            str(repo / ".gauntlet" / "runs"),
            "start",
            "--run-id",
            "direct-run",
            "--session-id",
            "direct-session",
            "--request",
            "Direct CLI request without a hook.",
            "--definition",
            str(_definition_file(repo)),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    assert json.loads(captured.out)["status"] == "DRAFT"


def test_hook_entrypoint_runs_failure_receipt_callback_and_returns_success(
    monkeypatch,
) -> None:
    root = Path(__file__).parents[2]
    spec = importlib.util.spec_from_file_location(
        "gauntlet_hook_entrypoint", root / "hooks" / "_entrypoint.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    received: list[tuple[dict[str, object], str]] = []

    def broken_handler(event):  # type: ignore[no-untyped-def]
        raise RuntimeError("unexpected hook failure")

    def receipt_callback(event, exc):  # type: ignore[no-untyped-def]
        received.append((event, type(exc).__name__))

    setattr(broken_handler, "__hook_failure_handler__", receipt_callback)
    monkeypatch.setattr(
        sys,
        "stdin",
        io.StringIO(
            json.dumps(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "entrypoint-session",
                    "cwd": "/tmp",
                    "prompt": "$gauntlet-guto explicit",
                }
            )
        ),
    )
    monkeypatch.setattr(sys, "stdout", io.StringIO())

    assert module.run(broken_handler) == 0
    assert received == [
        (
            {
                "hook_event_name": "UserPromptSubmit",
                "session_id": "entrypoint-session",
                "cwd": "/tmp",
                "prompt": "$gauntlet-guto explicit",
            },
            "RuntimeError",
        )
    ]
