# Gauntlet-Guto — estado de execução

- Plano aprovado: `tasks/plan.md` v1
- SHA-256 aprovado: `d2c46fe1e0acf2e93fbe493ffc633e5e7f005d5b4b1513504f6d9d9d610b7e04`
- Estado: `READY_TO_PUBLISH`
- Tarefa atual: `T19` — verificação/revisão e publicação
- Último checkpoint: `231 passed`; validator de source e dois archives; build wheel+sdist; clean-install `F-DST-001: PASS` em ambiente isolado.
- Próxima ação: publicar e conferir o SHA remoto.

## Emenda técnica J0 — D22 preservada

- `tasks/plan.md` permanece byte a byte no hash aprovado; ele não foi reescrito.
- A aceitação literal “zero hook/processo” conflita com a captura verbatim que o
  dono mandou preservar em D22: o Codex atual ignora `matcher` em
  `UserPromptSubmit`.
- J0 passa a significar: um command hook local retorna vazio, com zero estado,
  ativação, contexto, rede, modelo, subagent e critic. A amostra diagnóstica desta
  auditoria mediu aproximadamente 46 ms de mediana em 30 execuções; não é SLA.
- B28 mantém explícita a condição para eliminar esse processo no futuro, sem
  transformar a limitação da plataforma em novo harness.

## Evidências

- Aprovação: mensagem do usuário nesta sessão com o hash exato.
- Hash local conferido: `sha256sum tasks/plan.md`.
- T01: `artifacts/evidence/T01/junit.xml` (`3 passed`) e `python -m build` sem warning.
- T03: `artifacts/evidence/T03/junit.xml` (`5 passed`).
- T07: `artifacts/evidence/T07/junit.xml` (`7 passed`).
- T02: `artifacts/evidence/T02/junit.xml` (`3 passed`).
- T05: `artifacts/evidence/T05/junit.xml` (`6 passed`).
- T08: `artifacts/evidence/T08/junit.xml` (`6 passed`).
- T09: `artifacts/evidence/T09/junit.xml` (`7 passed`).
- T04: `artifacts/evidence/T04/junit.xml` (`4 passed`); drift de crash consistency registrado como B15.
- J0 emendado: `tests/regression/test_fast_lane.py` executa o subprocesso real do
  hook, prova stdout/stderr vazios e zero `.gauntlet/`, e barra matcher fictício
  (`11 passed` na suíte focada com E2E/docs/skill contracts).
- T10: `artifacts/evidence/T10/junit.xml` (`5 passed`).
- T06: `artifacts/evidence/T06/junit.xml` (`3 passed`); `agents/openai.yaml` é o enforcement oficial explicit-only.
- T12: `artifacts/evidence/T12/junit.xml` (`7 passed`).
- T15: `artifacts/evidence/T15/junit.xml` (`11 passed`).
- T13: `artifacts/evidence/T13/junit.xml` (`10 passed`); Checkpoint C `22 passed`.
- T16: `artifacts/evidence/T16/junit.xml` (`6 passed`); Checkpoint D `32 passed`.
- T17: `artifacts/evidence/T17/junit.xml` (`8 passed`); integração T04+T17 `12 passed`.
- Integração pré-T18: `artifacts/evidence/pre-T18-full.xml` (`111 passed`).
- T18: `artifacts/evidence/T18/junit.xml` (`7 passed`) e `artifacts/benchmarks/smoke.json` (`6` runs; proxy determinístico; sem claim de superioridade).
- T19 local corrente: `231 passed`; validator de source+wheel+sdist e `F-DST-001: PASS`. Publicação ainda pendente.

## Bloqueios

- Externo/não executável pelo projeto: GitHub Actions não inicia enquanto a conta estiver bloqueada por billing (B16). A prova local equivalente permanece separada desse status.
