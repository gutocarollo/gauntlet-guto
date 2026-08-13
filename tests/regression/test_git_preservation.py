from __future__ import annotations

from pathlib import Path
import subprocess

from gauntlet_guto.evidence import EvidenceStatus
from gauntlet_guto.stop import StopReason, finalize


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        text=True,
        capture_output=True,
    ).stdout.strip()


def test_r_stp_001_timeout_and_no_progress_preserve_git_tree_and_artifacts(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Gauntlet Test")
    _git(repo, "config", "user.email", "gauntlet@example.invalid")
    tracked = repo / "tracked.txt"
    tracked.write_text("committed\n")
    _git(repo, "add", "tracked.txt")
    _git(repo, "commit", "-qm", "initial")
    tracked.write_text("working change\n")
    artifact = repo / "artifact.json"
    artifact.write_text('{"best": true}\n')

    before_head = _git(repo, "rev-parse", "HEAD")
    before_status = _git(repo, "status", "--porcelain=v1")
    before_tracked = tracked.read_bytes()
    before_artifact = artifact.read_bytes()

    for reason in (StopReason.TIME_BUDGET, StopReason.NO_PROGRESS):
        outcome = finalize(
            acceptance={"criterion": EvidenceStatus.PENDING},
            reason=reason,
            resume_cursor="continue criterion",
            best_known_ref=str(artifact),
        )
        assert outcome.reason is reason

    assert _git(repo, "rev-parse", "HEAD") == before_head
    assert _git(repo, "status", "--porcelain=v1") == before_status
    assert tracked.read_bytes() == before_tracked
    assert artifact.read_bytes() == before_artifact


def test_stop_runtime_contains_no_destructive_git_operation() -> None:
    source = Path("src/gauntlet_guto/stop.py").read_text().lower()
    forbidden = ("git reset", "git checkout", "git clean", "unlink(", "rmtree(")

    assert all(token not in source for token in forbidden)
