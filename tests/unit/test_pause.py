from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path

import pytest

from gauntlet_guto.pause import (
    DEFAULT_PAUSE_DURATION,
    PauseRecord,
    PauseStatus,
    PauseStore,
)
from gauntlet_guto.store import UnsafeManagedPathError


NOW = datetime(2026, 8, 13, 18, 0, tzinfo=timezone.utc)


def _run_dir(tmp_path: Path, run_id: str = "run-one") -> Path:
    path = tmp_path / "runs" / run_id
    path.mkdir(parents=True)
    return path


def test_f_pause_001_default_pause_is_exactly_24_hours(tmp_path: Path) -> None:
    store = PauseStore(_run_dir(tmp_path), clock=lambda: NOW)

    record = store.pause("run-one", reason="Stop until tomorrow")

    assert DEFAULT_PAUSE_DURATION == timedelta(hours=24)
    assert record.paused_at == NOW
    assert record.resume_after == NOW + timedelta(hours=24)
    assert record.status_at(NOW + timedelta(hours=23, minutes=59)) is PauseStatus.ACTIVE
    assert record.status_at(NOW + timedelta(hours=24)) is PauseStatus.EXPIRED


def test_f_pause_002_explicit_utc_resume_time_is_normalized(tmp_path: Path) -> None:
    store = PauseStore(_run_dir(tmp_path), clock=lambda: NOW)

    record = store.pause(
        "run-one",
        reason="Wait for maintenance window",
        resume_after="2026-08-14T01:00:00-03:00",
    )

    assert record.resume_after == datetime(2026, 8, 14, 4, 0, tzinfo=timezone.utc)


def test_q_pause_001_expiry_does_not_auto_resume_or_remove_marker(
    tmp_path: Path,
) -> None:
    run_dir = _run_dir(tmp_path)
    store = PauseStore(run_dir, clock=lambda: NOW)
    original = store.pause("run-one", reason="Deliberate pause", duration=timedelta(seconds=1))

    expired_store = PauseStore(run_dir, clock=lambda: NOW + timedelta(seconds=2))
    expired = expired_store.load("run-one")

    assert expired is not None
    assert expired == original
    assert expired_store.status("run-one") is PauseStatus.EXPIRED
    assert (run_dir / "pause.json").is_file()


def test_f_pause_003_resume_is_explicit_and_removes_the_record(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    store = PauseStore(run_dir, clock=lambda: NOW)
    paused = store.pause("run-one", reason="User requested pause")

    resumed = store.resume("run-one")

    assert resumed == paused
    assert store.load("run-one") is None
    assert not (run_dir / "pause.json").exists()
    assert store.resume("run-one") is None


def test_r_pause_001_record_round_trip_ignores_stale_derived_status() -> None:
    record = PauseRecord(
        run_id="run-one",
        paused_at=NOW,
        resume_after=NOW + timedelta(hours=1),
        reason="Round trip",
    )
    payload = record.to_dict(now=NOW)
    payload["status"] = "EXPIRED"

    restored = PauseRecord.from_dict(payload)

    assert restored == record
    assert restored.status_at(NOW) is PauseStatus.ACTIVE


def test_r_pause_002_invalid_duration_does_not_create_a_marker(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    store = PauseStore(run_dir, clock=lambda: NOW)

    with pytest.raises(ValueError, match="positive"):
        store.pause("run-one", reason="Invalid", duration=timedelta())

    assert not (run_dir / "pause.json").exists()


def test_r_pause_003_cross_run_identity_is_rejected(tmp_path: Path) -> None:
    run_dir = _run_dir(tmp_path)
    store = PauseStore(run_dir, clock=lambda: NOW)

    with pytest.raises(ValueError, match="bound to run-one"):
        store.pause("run-two", reason="Wrong run")

    assert not (run_dir / "pause.json").exists()


def test_r_pause_004_symlinked_pause_marker_is_rejected_without_external_mutation(
    tmp_path: Path,
) -> None:
    run_dir = _run_dir(tmp_path)
    external = tmp_path / "external.json"
    external.write_text(json.dumps({"sentinel": True}), encoding="utf-8")
    (run_dir / "pause.json").symlink_to(external)
    store = PauseStore(run_dir, clock=lambda: NOW)

    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.pause("run-one", reason="Must not escape")
    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.load("run-one")
    with pytest.raises(UnsafeManagedPathError, match="symlink"):
        store.resume("run-one")

    assert json.loads(external.read_text(encoding="utf-8")) == {"sentinel": True}
