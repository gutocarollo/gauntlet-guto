from __future__ import annotations

from io import BytesIO
from pathlib import Path
import shutil
import stat
import tarfile
import zipfile

import pytest

import scripts.clean_install_smoke as clean_install
import scripts.validate_package as package_validator
from scripts.validate_package import validate_archive, validate_repository
from scripts.clean_install_smoke import (
    ENVIRONMENT_SENTINEL,
    SmokeFailure,
    run_clean_install_smoke,
)


ROOT = Path(__file__).resolve().parents[2]
PUBLIC_SCHEMAS = (
    "schemas/evidence.schema.json",
    "schemas/run.schema.json",
    "schemas/state.schema.json",
)


def _issue_codes(issues: object) -> set[str]:
    return {issue.code for issue in issues}  # type: ignore[union-attr]


def _minimal_wheel(
    path: Path,
    *,
    version: str = "0.1.0",
    counterfeit_core: bool = False,
) -> None:
    source = ROOT / "src" / "gauntlet_guto"
    with zipfile.ZipFile(path, "w") as wheel:
        for module in source.rglob("*.py"):
            relative = module.relative_to(source)
            wheel.writestr(
                (Path("gauntlet_guto") / relative).as_posix(),
                (
                    b"# counterfeit same-version core\n"
                    if counterfeit_core and relative.as_posix() == "__init__.py"
                    else module.read_bytes()
                ),
            )
        metadata = f"gauntlet_guto-{version}.dist-info"
        wheel.writestr(
            f"{metadata}/METADATA",
            f"Metadata-Version: 2.4\nName: gauntlet-guto\nVersion: {version}\n"
            "Requires-Python: >=3.11\n",
        )
        wheel.writestr(
            f"{metadata}/WHEEL",
            "Wheel-Version: 1.0\nGenerator: F-DST-001\n"
            "Root-Is-Purelib: true\nTag: py3-none-any\n",
        )
        wheel.writestr(f"{metadata}/RECORD", "")
        wheel.writestr(f"{metadata}/licenses/LICENSE", (ROOT / "LICENSE").read_bytes())


def _minimal_sdist(path: Path, *, included_schemas: tuple[str, ...]) -> None:
    prefix = Path("gauntlet_guto-0.1.0")
    required = [
        ROOT / "LICENSE",
        ROOT / "README.md",
        ROOT / "pyproject.toml",
        *(ROOT / "src" / "gauntlet_guto").rglob("*.py"),
    ]
    required.extend(ROOT / schema for schema in included_schemas)
    with tarfile.open(path, "w:gz") as archive:
        for source in required:
            relative = source.relative_to(ROOT)
            data = source.read_bytes()
            info = tarfile.TarInfo((prefix / relative).as_posix())
            info.size = len(data)
            archive.addfile(info, BytesIO(data))


def test_q_dst_001_checkout_contract_and_links_validate() -> None:
    assert validate_repository(ROOT) == ()


def test_q_dst_001_wheel_contains_core_but_not_source_only_schemas(
    tmp_path: Path,
) -> None:
    wheel = tmp_path / "gauntlet_guto-0.1.0-py3-none-any.whl"
    _minimal_wheel(wheel)
    with zipfile.ZipFile(wheel) as archive:
        assert not any(name.startswith("schemas/") for name in archive.namelist())
    assert validate_archive(wheel, ROOT) == ()


def test_q_dst_002_sdist_contains_all_public_schemas(tmp_path: Path) -> None:
    sdist = tmp_path / "gauntlet_guto-0.1.0.tar.gz"
    _minimal_sdist(sdist, included_schemas=PUBLIC_SCHEMAS)

    assert validate_archive(sdist, ROOT) == ()


@pytest.mark.parametrize("missing_schema", PUBLIC_SCHEMAS)
def test_r_dst_002_sdist_without_public_schema_is_rejected(
    tmp_path: Path, missing_schema: str
) -> None:
    sdist = tmp_path / "gauntlet_guto-0.1.0.tar.gz"
    _minimal_sdist(
        sdist,
        included_schemas=tuple(
            schema for schema in PUBLIC_SCHEMAS if schema != missing_schema
        ),
    )

    issues = validate_archive(sdist, ROOT)

    assert "SDT001" in _issue_codes(issues)
    assert any(missing_schema in issue.message for issue in issues)


@pytest.mark.parametrize("missing_schema", PUBLIC_SCHEMAS)
def test_f_dst_002_source_checkout_requires_every_public_schema(
    tmp_path: Path, missing_schema: str
) -> None:
    checkout = tmp_path / "checkout"
    shutil.copytree(
        ROOT,
        checkout,
        ignore=shutil.ignore_patterns(
            ".git",
            ".venv",
            ".pytest_cache",
            ".harness",
            ".gauntlet",
            "artifacts",
            "build",
            "dist",
            "__pycache__",
            "*.egg-info",
        ),
    )
    (checkout / missing_schema).unlink()

    issues = validate_repository(checkout)

    assert "SCH001" in _issue_codes(issues)
    assert any(issue.path == missing_schema for issue in issues)


def test_f_dst_001_clean_install_locates_skill_and_completes_j0_j1(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    wheel = tmp_path / "gauntlet_guto-0.1.0-py3-none-any.whl"
    _minimal_wheel(wheel)
    monkeypatch.setenv(ENVIRONMENT_SENTINEL, "must-not-reach-any-child")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy-with-credentials.invalid")

    report = run_clean_install_smoke(wheel, plugin_source=ROOT)

    assert report.test_id == "F-DST-001"
    assert report.plugin_install_mode == (
        "codex-plugin" if shutil.which("codex") else "staged-fallback"
    )
    assert report.trusted_same_release is True
    assert report.isolated_home_codex_tmp is True
    assert report.module_secret_sentinel_absent is True
    assert report.hook_secret_sentinel_absent is True
    assert report.skill_relative_path == "skills/gauntlet-guto/SKILL.md"
    assert report.explicit_only is True
    assert report.ordinary_prompt_side_effects == 0
    assert report.explicit_invocation_captured is True
    assert report.start_status == "DRAFT"
    assert report.stale_hash_rejected is True
    assert report.exact_hash_status == "ACTIVE"
    assert report.global_codex_mutations == 0


def test_f_dst_001_rejects_cross_release_artifact_before_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = tmp_path / "gauntlet_guto-9.9.9-py3-none-any.whl"
    _minimal_wheel(wheel, version="9.9.9")

    def unexpected_execution(*args: object, **kwargs: object) -> object:
        raise AssertionError("untrusted release reached subprocess execution")

    monkeypatch.setattr(clean_install, "_run", unexpected_execution)
    with pytest.raises(SmokeFailure, match="not the same release"):
        run_clean_install_smoke(wheel, plugin_source=ROOT)


def test_f_dst_001_rejects_same_version_counterfeit_before_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    wheel = tmp_path / "gauntlet_guto-0.1.0-py3-none-any.whl"
    _minimal_wheel(wheel, counterfeit_core=True)

    def unexpected_execution(*args: object, **kwargs: object) -> object:
        raise AssertionError("counterfeit release reached subprocess execution")

    monkeypatch.setattr(clean_install, "_run", unexpected_execution)
    with pytest.raises(SmokeFailure, match="does not match trusted same-release"):
        run_clean_install_smoke(wheel, plugin_source=ROOT)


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
    assert {"ARC016", "WHL001"} <= codes
    assert {"ARC012", "ARC013"}.isdisjoint(codes)


def test_r_dst_001_content_checks_run_only_after_metadata_is_safe(
    tmp_path: Path,
) -> None:
    wheel = tmp_path / "bad-content.whl"
    with zipfile.ZipFile(wheel, "w") as handle:
        handle.writestr(
            "gauntlet_guto/provider_adapter.py",
            "import anthropic\nkey = OPENAI_API_KEY\n",
        )

    codes = _issue_codes(validate_archive(wheel, ROOT))
    assert {"ARC012", "ARC013", "ARC017", "WHL001"} <= codes


def test_r_dst_001_zip_bomb_is_rejected_before_any_content_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = tmp_path / "highly-compressible.zip"
    payload = b"\0" * (15 * 1024 * 1024)
    with zipfile.ZipFile(
        archive,
        "w",
        compression=zipfile.ZIP_DEFLATED,
        compresslevel=9,
    ) as handle:
        for index in range(9):
            handle.writestr(f"payload/chunk-{index}.bin", payload)

    reads = 0

    def forbidden_reader(*args: object, **kwargs: object) -> bytes:
        nonlocal reads
        reads += 1
        raise AssertionError("content reader ran before aggregate rejection")

    monkeypatch.setattr(package_validator, "_read_zip_member", forbidden_reader)
    issues = validate_archive(archive, ROOT)

    assert "ARC004" in _issue_codes(issues)
    assert reads == 0


def test_r_dst_001_tar_bomb_is_rejected_before_any_content_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = tmp_path / "highly-compressible.tar.gz"
    payload = b"\0" * (15 * 1024 * 1024)
    with tarfile.open(archive, "w:gz") as handle:
        for index in range(9):
            info = tarfile.TarInfo(f"payload/chunk-{index}.bin")
            info.size = len(payload)
            handle.addfile(info, BytesIO(payload))

    reads = 0

    def forbidden_reader(*args: object, **kwargs: object) -> bytes:
        nonlocal reads
        reads += 1
        raise AssertionError("content reader ran before aggregate rejection")

    monkeypatch.setattr(package_validator, "_read_tar_member", forbidden_reader)
    issues = validate_archive(archive, ROOT)

    assert "ARC004" in _issue_codes(issues)
    assert reads == 0
