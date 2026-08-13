from __future__ import annotations

from pathlib import Path
import stat
import tarfile
import zipfile

import pytest

from scripts.validate_package import validate_archive, validate_repository
from scripts.clean_install_smoke import run_clean_install_smoke


ROOT = Path(__file__).resolve().parents[2]


def _issue_codes(issues: object) -> set[str]:
    return {issue.code for issue in issues}  # type: ignore[union-attr]


def _minimal_wheel(path: Path) -> None:
    source = ROOT / "src" / "gauntlet_guto"
    with zipfile.ZipFile(path, "w") as wheel:
        for module in source.rglob("*.py"):
            relative = module.relative_to(source)
            wheel.writestr(
                (Path("gauntlet_guto") / relative).as_posix(),
                module.read_bytes(),
            )
        metadata = "gauntlet_guto-0.1.0.dist-info"
        wheel.writestr(
            f"{metadata}/METADATA",
            "Metadata-Version: 2.4\nName: gauntlet-guto\nVersion: 0.1.0\n"
            "Requires-Python: >=3.11\n",
        )
        wheel.writestr(
            f"{metadata}/WHEEL",
            "Wheel-Version: 1.0\nGenerator: F-DST-001\n"
            "Root-Is-Purelib: true\nTag: py3-none-any\n",
        )
        wheel.writestr(f"{metadata}/RECORD", "")
        wheel.writestr(f"{metadata}/licenses/LICENSE", (ROOT / "LICENSE").read_bytes())


def test_q_dst_001_checkout_contract_and_links_validate() -> None:
    assert validate_repository(ROOT) == ()


def test_q_dst_001_wheel_contains_the_complete_core(tmp_path: Path) -> None:
    wheel = tmp_path / "gauntlet_guto-0.1.0-py3-none-any.whl"
    _minimal_wheel(wheel)
    assert validate_archive(wheel, ROOT) == ()


def test_f_dst_001_clean_install_locates_skill_and_completes_j0_j1(
    tmp_path: Path,
) -> None:
    wheel = tmp_path / "gauntlet_guto-0.1.0-py3-none-any.whl"
    _minimal_wheel(wheel)

    report = run_clean_install_smoke(wheel, plugin_source=ROOT)

    assert report.test_id == "F-DST-001"
    assert report.skill_relative_path == "skills/gauntlet-guto/SKILL.md"
    assert report.explicit_only is True
    assert report.ordinary_prompt_side_effects == 0
    assert report.explicit_invocation_captured is True
    assert report.start_status == "DRAFT"
    assert report.stale_hash_rejected is True
    assert report.exact_hash_status == "ACTIVE"
    assert report.global_codex_mutations == 0


@pytest.mark.parametrize(
    ("member", "code"),
    [
        ("../escape.py", "ARC005"),
        ("gauntlet_guto-0.1.0/.gauntlet/state.json", "ARC009"),
        ("gauntlet_guto-0.1.0/raw-transcript.jsonl", "ARC015"),
        ("gauntlet_guto-0.1.0/.env.production", "ARC014"),
        ("gauntlet_guto-0.1.0/private.pem", "ARC014"),
    ],
)
def test_r_dst_001_archive_rejects_unsafe_or_private_members(
    tmp_path: Path, member: str, code: str
) -> None:
    archive = tmp_path / "malicious.zip"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(member, "not-distributable")

    assert code in _issue_codes(validate_archive(archive, ROOT))


def test_r_dst_001_archive_rejects_links_without_extracting(tmp_path: Path) -> None:
    archive = tmp_path / "malicious.tar.gz"
    target = tmp_path / "payload"
    target.write_text("ignored", encoding="utf-8")
    with tarfile.open(archive, "w:gz") as handle:
        handle.add(target, arcname="gauntlet_guto-0.1.0/payload")
        info = tarfile.TarInfo("gauntlet_guto-0.1.0/link")
        info.type = tarfile.SYMTYPE
        info.linkname = "../../outside"
        handle.addfile(info)

    assert "ARC007" in _issue_codes(validate_archive(archive, ROOT))


def test_r_dst_001_zip_rejects_symbolic_links_without_extracting(
    tmp_path: Path,
) -> None:
    archive = tmp_path / "malicious.zip"
    link = zipfile.ZipInfo("link-to-outside")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(link, "../../outside")

    assert "ARC007" in _issue_codes(validate_archive(archive, ROOT))


def test_r_dst_001_wheel_rejects_missing_core_and_model_adapter(
    tmp_path: Path,
) -> None:
    wheel = tmp_path / "bad.whl"
    with zipfile.ZipFile(wheel, "w") as handle:
        handle.writestr(
            "gauntlet_guto/claude_adapter.py",
            "import anthropic\nkey = OPENAI_API_KEY\n",
        )

    codes = _issue_codes(validate_archive(wheel, ROOT))
    assert {"ARC012", "ARC013", "ARC016", "WHL001"} <= codes
