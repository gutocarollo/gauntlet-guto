from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
DOC_PATHS = (
    ROOT / "README.md",
    ROOT / "docs/audit/orions-belt-root-cause.md",
    ROOT / "docs/audit/orions-gauntlet-migration-matrix.md",
    ROOT / "docs/architecture/runtime.md",
    ROOT / "docs/backlog.md",
)

EXPECTED_GATES = [
    "dev-doctor",
    "marathon-reinject",
    "git-doctor",
    "lessons-inject",
    "harness-freshness",
    "harness-block-guard",
    "request-reinject",
    "lei-zero-kickoff",
    "request-ledger",
    "exploration-kickoff",
    "council-gate",
    "subagent-throttle",
    "ds-gate-posttool",
    "deliverable-scrub-gate",
    "subagent-release",
    "marathon-precompact",
    "completion-gate",
    "clarification-stop-gate",
    "marathon-stop-gate",
    "reap-leaks",
    "capture_stop.py",
]

EXPECTED_ORION_HOOKS = [
    "dev-doctor.sh",
    "marathon-reinject.sh",
    "git-doctor.sh",
    "lessons-inject.sh",
    "harness-freshness.sh",
    "harness-block-guard.py",
    "request-reinject.py",
    "lei-zero-kickoff.py",
    "request-ledger.py",
    "exploration-kickoff.py",
    "understand-context-inject.py",
    "council-gate.py",
    "understand-apps-diff-guard.sh",
    "subagent-throttle.sh",
    "clarification-plan-gate.py",
    "ds-gate-posttool.sh",
    "subagent-release.sh",
    "deliverable-scrub-gate.sh",
    "marathon-precompact.sh",
    "completion-gate.py",
    "clarification-stop-gate.py",
    "ui-evidence-gate.sh",
    "marathon-stop-gate.sh",
    "reap-leaks.sh",
]

EXPECTED_HOOKIFY = [
    "bare-python",
    "relative-cd",
    "mass-sed",
    "web-dev-port",
    "no-scaley-dropdown",
    "icones-lucide",
    "db-port-5432",
    "<prefix>-prod-destroy",
    "<prefix>-prod-image-source",
    "<prefix>-prod-prune",
    "<prefix>-prod-push-latest",
    "<prefix>-prod-update-monitor",
    "blast-radius-core",
    "data-contract",
]

EXPECTED_COUNCIL_STAGES = [
    "ANCHOR",
    "PHASE-PLAN",
    "ITEM-PLAN",
    "SLICE",
    "VALIDATION",
    "LOCAL-COMMIT",
    "QUALITY",
    "SIMPLIFICATION",
    "ADVERSARIAL",
    "DELIVERY",
]

EXPECTED_RELEASE_GATES = [
    "contract",
    "graph_schema",
    "graph_tests",
    "evals",
    "eval_tests",
    "observability_tests",
    "knowledge_tests",
    "ingest_tests",
    "corpus_freshness",
    "proof_tests",
    "evidence_tests",
    "integration_tests",
    "schema_negative_tests",
    "template_python",
    "template_shell",
    "docs",
    "readme_freshness",
    "references",
    "template_boundary",
    "distribution_boundary",
    "diff_check",
]


def _read(path: Path) -> str:
    assert path.is_file(), f"documento obrigatório ausente: {path.relative_to(ROOT)}"
    return path.read_text(encoding="utf-8")


def _fold(text: str) -> str:
    return "".join(
        char
        for char in unicodedata.normalize("NFKD", text.casefold())
        if not unicodedata.combining(char)
    )


def test_f_doc_001_decisions_and_orion_mechanisms_are_nominal() -> None:
    runtime = _read(ROOT / "docs/architecture/runtime.md")
    audit = _read(ROOT / "docs/audit/orions-belt-root-cause.md")

    missing_decisions = [
        f"D{number}"
        for number in range(1, 25)
        if not re.search(rf"^\|\s*D{number}\s*\|", runtime, flags=re.MULTILINE)
    ]
    assert not missing_decisions, f"decisões não documentadas nominalmente: {missing_decisions}"

    gate_rows = re.findall(
        r"^\|\s*G\d{2}\s*\|\s*`([^`]+)`\s*\|", audit, flags=re.MULTILINE
    )
    assert gate_rows == EXPECTED_GATES
    assert len(gate_rows) == 21


def _id_rows(text: str, prefix: str) -> list[tuple[int, str]]:
    return [
        (int(number), name.replace("`", "").strip())
        for number, name in re.findall(
            rf"^\|\s*{prefix}(\d{{2}})\s*\|\s*([^|]+?)\s*\|",
            text,
            flags=re.MULTILINE,
        )
    ]


def _id_table_cells(text: str, prefix: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in text.splitlines():
        if re.match(rf"^\|\s*{prefix}\d{{2}}\s*\|", line):
            rows.append([cell.strip() for cell in line.strip().strip("|").split("|")])
    return rows


INVENTORY_COUNTS = {
    "GL": 16,
    "LE": 19,
    "TM": 5,
    "CG": 11,
    "HL": 32,
    "OS": 14,
    "OT": 9,
    "OI": 26,
    "OE": 10,
    "GH": 2,
    "GG": 50,
    "GP": 14,
    "GB": 15,
    "GV": 14,
    "GR": 16,
    "HM": 19,
}


def _validate_comparative_inventory(report: str) -> None:
    """Reject silent row removal and empty decision/rationale cells."""

    for prefix, count in INVENTORY_COUNTS.items():
        rows = _id_table_cells(report, prefix)
        assert [int(cells[0][2:]) for cells in rows] == list(
            range(1, count + 1)
        ), prefix
        for cells in rows:
            assert len(cells) >= 3, (prefix, cells)
            if len(cells) >= 4:
                assert cells[-2], prefix
            assert cells[-1], prefix


def test_f_doc_002_comparative_inventory_is_nominal_and_contiguous() -> None:
    report = _read(ROOT / "docs/audit/orions-gauntlet-migration-matrix.md")

    _validate_comparative_inventory(report)

    hooks = _id_rows(report, "OH")
    assert [number for number, _ in hooks] == list(range(1, 25))
    assert [name for _, name in hooks] == EXPECTED_ORION_HOOKS

    helpers = _id_rows(report, "OU")
    assert [name for _, name in helpers] == ["marathon-locate.sh", "provision-push.sh"]

    hookify = _id_rows(report, "HF")
    assert [number for number, _ in hookify] == list(range(1, 15))
    assert [name for _, name in hookify] == EXPECTED_HOOKIFY

    council = _id_rows(report, "CS")
    assert [name for _, name in council] == EXPECTED_COUNCIL_STAGES

    release = _id_rows(report, "RG")
    assert [name for _, name in release] == EXPECTED_RELEASE_GATES

    for prefix, count in INVENTORY_COUNTS.items():
        assert [number for number, _ in _id_rows(report, prefix)] == list(
            range(1, count + 1)
        ), prefix

    status_markers = (
        "MIGRADO",
        "ADAPTADO",
        "IMPLEMENTADO",
        "PARCIAL",
        "NOVO",
        "REJEITADO",
        "COMPÕE",
        "SUBSTITUÍDO",
    )
    for prefix in ("GP", "GB", "GV", "GR", "HM"):
        for cells in _id_table_cells(report, prefix):
            assert len(cells) == 4, (prefix, cells)
            assert any(marker in cells[2] for marker in status_markers), (prefix, cells)
            assert cells[3], (prefix, cells)

    for claim in (
        "**24** = 17 default + 7 condicionais",
        "| Scripts físicos em `templates/.harness/hooks` | **26** |",
        "há 14 templates físicos",
        "| Suites autorais em `templates/tests` | **26** |",
        "todos os 21 release gates",
        "43 templates Claude e 21 Codex máximos",
        "A soma das famílias é 87",
    ):
        assert claim in report


@pytest.mark.parametrize(
    ("row_prefix", "row_id"),
    (("| GH01 ", "GH01"), ("| OE01 ", "OE01")),
)
def test_r_doc_002_comparative_inventory_rejects_missing_rows(
    row_prefix: str, row_id: str
) -> None:
    report = _read(ROOT / "docs/audit/orions-gauntlet-migration-matrix.md")
    mutated = "\n".join(
        line for line in report.splitlines() if not line.startswith(row_prefix)
    )

    with pytest.raises(AssertionError, match=row_id[:2]):
        _validate_comparative_inventory(mutated)


@pytest.mark.parametrize("row_id", ("GG01", "GL01"))
def test_r_doc_003_comparative_inventory_rejects_blank_status_and_reason(
    row_id: str,
) -> None:
    report = _read(ROOT / "docs/audit/orions-gauntlet-migration-matrix.md")
    rows = _id_table_cells(report, row_id[:2])
    original = next(cells for cells in rows if cells[0] == row_id)
    mutated_cells = [*original]
    mutated_cells[-2:] = ["", ""]
    mutated_row = "| " + " | ".join(mutated_cells) + " |"
    original_row = "| " + " | ".join(original) + " |"

    with pytest.raises(AssertionError, match=row_id[:2]):
        _validate_comparative_inventory(report.replace(original_row, mutated_row))


def test_q_doc_001_quantitative_claims_have_status_source_and_caveat() -> None:
    audit = _read(ROOT / "docs/audit/orions-belt-root-cause.md")
    start = "<!-- quantitative-evidence:start -->"
    end = "<!-- quantitative-evidence:end -->"
    assert audit.count(start) == audit.count(end) == 1
    registry = audit.split(start, 1)[1].split(end, 1)[0]

    rows = [line for line in registry.splitlines() if re.match(r"^\|\s*M\d{2}\s*\|", line)]
    assert len(rows) >= 15
    labels: set[str] = set()
    for row in rows:
        cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
        assert len(cells) == 7, f"linha quantitativa malformada: {row}"
        metric_id, _claim, value, label, source, locator, caveat = cells
        assert re.fullmatch(r"M\d{2}", metric_id)
        assert any(char.isdigit() for char in value), f"valor sem número: {row}"
        assert label in {"provado", "inferido", "não provado"}, f"rótulo inválido: {row}"
        assert source.startswith("[") or source.startswith("`"), f"fonte ausente: {row}"
        assert locator not in {"", "—"}, f"localizador ausente: {row}"
        assert caveat not in {"", "—"}, f"caveat ausente: {row}"
        labels.add(label)

    assert labels == {"provado", "inferido", "não provado"}
    for marker in ("14h08m17s", "20h32m35s", "258.734.831", "98,0%", "69%", "1,86 s", "15×", "2,56 s"):
        assert marker in registry, f"métrica aprovada ausente: {marker}"


def test_r_doc_001_forbidden_causalities_are_rejected() -> None:
    corpus = "\n".join(_read(path) for path in DOC_PATHS)
    patterns = (
        re.compile(r"cache\s+(?:estava\s+)?ausente"),
        re.compile(r"gauntlet\s+(?:e|funciona)\s+perfeit"),
        re.compile(r"council\s+sozinh[oa].{0,80}(?:zer|esgot).{0,40}(?:100\s*%|assinatura|quota)"),
    )
    bad_fixtures = (
        "o cache estava ausente",
        "o gauntlet é perfeito",
        "o council sozinho zerou 100% da assinatura",
    )
    for pattern, fixture in zip(patterns, bad_fixtures, strict=True):
        assert pattern.search(_fold(fixture)), f"regra não detecta fixture: {fixture}"
        assert not pattern.search(_fold(corpus)), f"causalidade proibida encontrada: {pattern.pattern}"

    assert "não estabelece causalidade" in corpus
    assert "contrafactual" in corpus
