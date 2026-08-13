from __future__ import annotations

import re
import unicodedata
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DOC_PATHS = (
    ROOT / "README.md",
    ROOT / "docs/audit/orions-belt-root-cause.md",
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
