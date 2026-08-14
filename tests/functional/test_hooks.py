from __future__ import annotations

import json
from pathlib import Path

import pytest

from gauntlet_guto.binding import RunBinding
from gauntlet_guto.contracts import (
    Boundaries,
    Criterion,
    ProofContract,
    RunContract,
    RunStatus,
)
from gauntlet_guto.hook_runtime import (
    HookBindingError,
    SessionActivation,
    SessionBindingRegistry,
    activate_session,
    repository_identity_for_root,
    handle_precompact,
    handle_session_start,
    handle_user_prompt,
    attach_definition_requests,
)
from gauntlet_guto.cli import main
from gauntlet_guto.request_ledger import RequestLedger
from gauntlet_guto.store import RunStore


REPOSITORY_IDENTITY = "gutocarollo/gauntlet-guto"


def _approved_run(repo: Path) -> tuple[RunStore, RunBinding]:
    store = RunStore(repo / ".gauntlet" / "runs")
    contract = RunContract(
        run_id="run-one",
        session_id="definition-session",
        request_verbatim="$gauntlet-guto build the bounded feature",
        objective="Complete the bounded feature with current evidence.",
        criteria=(
            Criterion(
                id="criterion-one",
                statement="The focused proof passes.",
                proof_contract=ProofContract(
                    proof_type="command",
                    procedure="python -m pytest -q tests/functional/test_hooks.py",
                    success_condition="exit code 0",
                ),
            ),
        ),
        boundaries=Boundaries(constraints=("Do not delete commits.",)),
    )
    store.create_draft(contract)
    store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    return store, RunBinding(REPOSITORY_IDENTITY, "run-one", "definition-session")


def _event(repo: Path, session_id: str, event: str, **extra: object) -> dict[str, object]:
    return {
        "session_id": session_id,
        "cwd": str(repo),
        "hook_event_name": event,
        **extra,
    }


def test_f_hok_001_same_run_captures_compacts_and_reinjects(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    store, durable_binding = _approved_run(repo)
    activation = activate_session(
        repo,
        run_id="run-one",
        active_session_id="codex-session-one",
        repository_identity=REPOSITORY_IDENTITY,
    )
    assert activation.run_binding == durable_binding

    prompt_event = _event(
        repo,
        "codex-session-one",
        "UserPromptSubmit",
        prompt="Continue criterion one without changing the contract.",
    )
    assert handle_user_prompt(prompt_event) is None
    assert handle_user_prompt(
        _event(
            repo,
            "codex-session-one",
            "UserPromptSubmit",
            prompt="D24 - A.",
        )
    ) is None

    ledger = RequestLedger(repo / ".gauntlet" / "requests")
    assert [(record.kind, record.text) for record in ledger.records(durable_binding)] == [
        ("anchor", "$gauntlet-guto build the bounded feature"),
        ("amendment", "Continue criterion one without changing the contract."),
        ("amendment", "D24 - A."),
    ]

    compact_event = _event(
        repo,
        "codex-session-one",
        "PreCompact",
        turn_id="turn-one",
        trigger="auto",
    )
    assert handle_precompact(compact_event) is True
    capsule_path = store.run_dir("run-one") / "capsule.json"
    before_state = (store.run_dir("run-one") / "state.json").read_bytes()
    assert capsule_path.is_file()

    output = handle_session_start(
        _event(repo, "codex-session-one", "SessionStart", source="compact")
    )
    assert output is not None
    specific = output["hookSpecificOutput"]
    assert specific["hookEventName"] == "SessionStart"
    context = specific["additionalContext"]
    assert "Gauntlet context: run-one" in context
    assert "Complete the bounded feature" in context
    assert "next action:" in context
    assert "D24: A. [request:3]" in context
    assert "$gauntlet-guto build" not in context
    assert "transcript" not in context.lower()
    assert len(context) < 12_000
    assert (store.run_dir("run-one") / "state.json").read_bytes() == before_state


def test_f_hok_001_mismatched_session_is_a_true_noop(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    store, durable_binding = _approved_run(repo)
    activate_session(
        repo,
        run_id="run-one",
        active_session_id="bound-session",
        repository_identity=REPOSITORY_IDENTITY,
    )
    before = {
        path.relative_to(repo): path.read_bytes()
        for path in repo.rglob("*")
        if path.is_file()
    }

    assert (
        handle_user_prompt(
            _event(
                repo,
                "foreign-session",
                "UserPromptSubmit",
                prompt="This belongs somewhere else.",
            )
        )
        is None
    )
    assert (
        handle_precompact(
            _event(repo, "foreign-session", "PreCompact", trigger="manual")
        )
        is False
    )
    assert (
        handle_session_start(
            _event(repo, "foreign-session", "SessionStart", source="resume")
        )
        is None
    )
    assert [
        (record.kind, record.text)
        for record in RequestLedger(repo / ".gauntlet" / "requests").records(
            durable_binding
        )
    ] == [("anchor", "$gauntlet-guto build the bounded feature")]
    after = {
        path.relative_to(repo): path.read_bytes()
        for path in repo.rglob("*")
        if path.is_file()
    }
    assert after == before
    assert (store.run_dir("run-one") / "capsule.json").is_file()


def test_new_session_requires_explicit_skill_resume(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _approved_run(repo)

    startup = _event(repo, "new-session", "SessionStart", source="startup")
    assert handle_session_start(startup) is None
    assert SessionBindingRegistry(repo).load("new-session") is None

    ordinary = _event(
        repo,
        "new-session",
        "UserPromptSubmit",
        prompt="resume run-one",
    )
    assert handle_user_prompt(ordinary) is None
    assert SessionBindingRegistry(repo).load("new-session") is None

    explicit = _event(
        repo,
        "new-session",
        "UserPromptSubmit",
        prompt="$gauntlet-guto resume run-one",
    )
    output = handle_user_prompt(explicit)
    assert output is not None
    assert "Gauntlet context: run-one" in output["hookSpecificOutput"]["additionalContext"]
    assert output["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert SessionBindingRegistry(repo).load("new-session") is not None


def test_explicit_first_invocation_exposes_session_without_creating_state(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    output = handle_user_prompt(
        _event(
            repo,
            "codex-session-one",
            "UserPromptSubmit",
            prompt="$gauntlet-guto define a bounded run",
        )
    )

    assert output is not None
    assert output["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    context = output["hookSpecificOutput"]["additionalContext"]
    assert "Codex session id: codex-session-one" in context
    assert f"Repository root: {repo}" in context
    assert (repo / ".gauntlet").is_dir()
    follow_up = _event(
        repo,
        "codex-session-one",
        "UserPromptSubmit",
        prompt="Keep the two-hour boundary.",
    )
    assert handle_user_prompt(follow_up) is None

    binding = RunBinding(repo.as_posix(), "run-one", "codex-session-one")
    source_count, copied = attach_definition_requests(
        repo,
        binding=binding,
        request_verbatim="$gauntlet-guto define a bounded run",
    )
    records = RequestLedger(repo / ".gauntlet" / "requests").records(binding)
    assert source_count == copied == 2
    assert [(record.kind, record.text) for record in records] == [
        ("anchor", "$gauntlet-guto define a bounded run"),
        ("amendment", "Keep the two-hour boundary."),
    ]


def test_activation_cli_binds_only_an_approved_local_run(
    tmp_path: Path, capsys
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _approved_run(repo)

    code = main(
        [
            "--store",
            str(repo / ".gauntlet" / "runs"),
            "activate",
            "run-one",
            "--session-id",
            "codex-current",
            "--repository-root",
            str(repo),
            "--repository-identity",
            REPOSITORY_IDENTITY,
        ]
    )

    captured = capsys.readouterr()
    assert code == 0
    assert captured.err == ""
    activation = json.loads(captured.out)["activated"]
    assert activation["active_session_id"] == "codex-current"
    assert activation["run_binding"]["run_id"] == "run-one"
    assert SessionBindingRegistry(repo).load("codex-current") is not None


def test_binding_registry_rejects_symlinked_scope_without_external_mutation(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    (repo / ".gauntlet").mkdir(parents=True)
    registry = SessionBindingRegistry(repo)
    external = tmp_path / "external-bindings"
    external.mkdir()
    sentinel = external / "sentinel.txt"
    sentinel.write_text("unchanged")
    registry.root.symlink_to(external, target_is_directory=True)
    activation = SessionActivation(
        repo.as_posix(),
        "codex-session",
        RunBinding(REPOSITORY_IDENTITY, "run-one", "definition-session"),
    )

    with pytest.raises(HookBindingError, match="symlink"):
        registry.save(activation)
    with pytest.raises(HookBindingError, match="symlink"):
        registry.load("codex-session")

    assert {path.name: path.read_bytes() for path in external.iterdir()} == {
        "sentinel.txt": b"unchanged"
    }


def test_repository_metadata_symlink_is_rejected_without_external_mutation(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _approved_run(repo)
    external = tmp_path / "external-repository.json"
    external.write_text('{"repository_identity":"external"}\n')
    metadata = repo / ".gauntlet" / "repository.json"
    metadata.symlink_to(external)
    before = external.read_bytes()

    with pytest.raises(HookBindingError, match="symlink"):
        repository_identity_for_root(repo)
    with pytest.raises(HookBindingError, match="symlink"):
        activate_session(
            repo,
            run_id="run-one",
            active_session_id="codex-session",
            repository_identity=REPOSITORY_IDENTITY,
        )

    assert external.read_bytes() == before


def test_hook_manifest_uses_supported_plugin_location_and_has_no_stop() -> None:
    root = Path(__file__).parents[2]
    manifest = json.loads((root / "hooks" / "hooks.json").read_text())

    assert not (root / ".codex-plugin" / "hooks.json").exists()
    assert set(manifest["hooks"]) == {
        "PreCompact",
        "SessionStart",
        "UserPromptSubmit",
    }
    assert "Stop" not in json.dumps(manifest)
    commands = [
        hook["command"]
        for registrations in manifest["hooks"].values()
        for registration in registrations
        for hook in registration["hooks"]
    ]
    assert all("${PLUGIN_ROOT}/hooks/" in command for command in commands)
