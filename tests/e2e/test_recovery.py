from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

from gauntlet_guto.binding import RunBinding
from gauntlet_guto.clock import Deadline
from gauntlet_guto.contracts import Criterion, ProofContract, RunContract, RunStatus
from gauntlet_guto.evidence import EvidenceStatus
from gauntlet_guto.hook_runtime import (
    SessionBindingRegistry,
    activate_session,
    handle_precompact,
    handle_session_start,
    handle_user_prompt,
)
from gauntlet_guto.progress import NO_PROGRESS
from gauntlet_guto.stop import (
    NoProgressTracker,
    ProgressAction,
    RunOutcomeStatus,
    StopReason,
    before_action,
    finalize,
)
from gauntlet_guto.store import RunStore


@dataclass
class FakeClock:
    value: float

    def now(self) -> float:
        return self.value


def _active_run(repo: Path, *, run_id: str = "recovery-run") -> tuple[RunStore, RunBinding]:
    contract = RunContract(
        run_id=run_id,
        session_id="definition-session",
        request_verbatim="$gauntlet-guto execute recoverable work",
        objective="Preserve bounded work and recover only by exact binding.",
        criteria=(
            Criterion(
                "preserved",
                "The best-known artifact survives a bounded stop.",
                ProofContract("artifact", "read the artifact", "bytes are unchanged"),
            ),
            Criterion(
                "remaining",
                "The resume cursor names the remaining work.",
                ProofContract("artifact", "read the outcome", "cursor is explicit"),
            ),
        ),
    )
    store = RunStore(repo / ".gauntlet" / "runs")
    store.create_draft(contract)
    store.approve_contract(
        contract.run_id,
        contract_hash=contract.contract_hash,
        contract_version=contract.version,
    )
    return store, RunBinding(repo.as_posix(), run_id, contract.session_id)


def _event(repo: Path, session_id: str, name: str, **extra: str) -> dict[str, str]:
    return {
        "session_id": session_id,
        "cwd": str(repo),
        "hook_event_name": name,
        **extra,
    }


def test_f_e2e_004_deadline_and_no_progress_preserve_partial_work(
    tmp_path: Path,
) -> None:
    """J2 exits honestly without deleting the best candidate or losing its cursor."""

    repo = tmp_path / "bounded-repository"
    repo.mkdir()
    store, _ = _active_run(repo, run_id="bounded-run")
    best_known = repo / "artifacts" / "best-known.txt"
    best_known.parent.mkdir(parents=True)
    best_known.write_bytes(b"keep this partial result\n")
    original_bytes = best_known.read_bytes()

    clock = FakeClock(7_199.0)
    deadline = Deadline(started_at=0.0)
    assert before_action(deadline, clock, requested_timeout=60.0) == 1.0
    clock.value = 7_200.0
    assert before_action(deadline, clock, requested_timeout=60.0) == 0.0

    work_calls = 0
    if before_action(deadline, clock, requested_timeout=60.0) > 0:
        work_calls += 1
    assert work_calls == 0

    acceptance = {
        "preserved": EvidenceStatus.PASS,
        "remaining": EvidenceStatus.PENDING,
    }
    timeout_outcome = finalize(
        acceptance=acceptance,
        reason=StopReason.TIME_BUDGET,
        resume_cursor="package-remaining",
        best_known_ref=str(best_known),
    )
    assert timeout_outcome.status is RunOutcomeStatus.PARTIAL
    assert timeout_outcome.resume_cursor == "package-remaining"
    assert timeout_outcome.best_known_ref == str(best_known)

    tracker = NoProgressTracker()
    assert (
        tracker.observe(NO_PROGRESS, strategy="repeat focused command")
        is ProgressAction.ALTERNATIVE_REQUIRED
    )
    assert tracker.is_material_alternative("inspect saved artifact")
    assert (
        tracker.observe(NO_PROGRESS, strategy="inspect saved artifact")
        is ProgressAction.STOP
    )
    no_progress_outcome = finalize(
        acceptance=acceptance,
        reason=StopReason.NO_PROGRESS,
        resume_cursor="package-remaining",
        best_known_ref=str(best_known),
    )
    assert no_progress_outcome.status is RunOutcomeStatus.PARTIAL
    assert no_progress_outcome.resume_cursor == timeout_outcome.resume_cursor
    assert no_progress_outcome.best_known_ref == timeout_outcome.best_known_ref
    assert best_known.read_bytes() == original_bytes

    state = store.load_state("bounded-run")
    store.save_state(
        replace(
            state,
            status=RunStatus.PARTIAL,
            updated_at="2026-08-13T21:10:00Z",
        )
    )
    assert store.load_state("bounded-run").status is RunStatus.PARTIAL
    assert best_known.read_bytes() == original_bytes


def test_f_e2e_005_cross_session_recovery_requires_literal_resume(
    tmp_path: Path,
) -> None:
    """J4: compact/reinject is exact; a new session opts in with literal resume."""

    repo = tmp_path / "recoverable-repository"
    repo.mkdir()
    store, durable_binding = _active_run(repo)
    old_session = "codex-session-old"
    new_session = "codex-session-new"
    activate_session(
        repo,
        run_id="recovery-run",
        active_session_id=old_session,
        repository_identity=durable_binding.repository_identity,
    )

    assert (
        handle_user_prompt(
            _event(
                repo,
                old_session,
                "UserPromptSubmit",
                prompt="The partial artifact exists; continue from the remaining criterion.",
            )
        )
        is None
    )
    assert handle_precompact(_event(repo, old_session, "PreCompact", trigger="auto"))
    capsule_path = store.run_dir("recovery-run") / "capsule.json"
    assert capsule_path.is_file()

    old_output = handle_session_start(
        _event(repo, old_session, "SessionStart", source="compact")
    )
    assert old_output is not None
    old_context = old_output["hookSpecificOutput"]["additionalContext"]
    assert "Gauntlet context: recovery-run" in old_context
    assert "next action:" in old_context

    assert (
        handle_session_start(
            _event(repo, new_session, "SessionStart", source="startup")
        )
        is None
    )
    assert SessionBindingRegistry(repo).load(new_session) is None
    assert (
        handle_user_prompt(
            _event(
                repo,
                new_session,
                "UserPromptSubmit",
                prompt="resume recovery-run",
            )
        )
        is None
    )
    assert SessionBindingRegistry(repo).load(new_session) is None

    resumed = handle_user_prompt(
        _event(
            repo,
            new_session,
            "UserPromptSubmit",
            prompt="$gauntlet-guto resume recovery-run",
        )
    )
    assert resumed is not None
    resumed_context = resumed["hookSpecificOutput"]["additionalContext"]
    assert resumed_context == old_context
    activation = SessionBindingRegistry(repo).load(new_session)
    assert activation is not None
    assert activation.active_session_id == new_session
    assert activation.run_binding == durable_binding

    foreign = tmp_path / "foreign-repository"
    foreign.mkdir()
    assert (
        handle_session_start(
            _event(foreign, new_session, "SessionStart", source="startup")
        )
        is None
    )
    assert not (foreign / ".gauntlet").exists()
