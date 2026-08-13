# Gauntlet-Guto — estado de execução

- Plano aprovado: `tasks/plan.md` v1
- SHA-256 aprovado: `d2c46fe1e0acf2e93fbe493ffc633e5e7f005d5b4b1513504f6d9d9d610b7e04`
- Estado: `BUILD_ACTIVE`
- Tarefa atual: `T19` — verificação/revisão e publicação
- Último checkpoint: aceite local T19; validator, 129 testes, build, dois archives e clean-install J0/J1 passaram.
- Próxima ação: executar guto-verify e guto-review, corrigir findings materiais, então publicar e conferir o SHA remoto.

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
- T10: `artifacts/evidence/T10/junit.xml` (`5 passed`).
- T06: `artifacts/evidence/T06/junit.xml` (`3 passed`); `agents/openai.yaml` é o enforcement oficial explicit-only.
- T12: `artifacts/evidence/T12/junit.xml` (`7 passed`).
- T15: `artifacts/evidence/T15/junit.xml` (`11 passed`).
- T13: `artifacts/evidence/T13/junit.xml` (`10 passed`); Checkpoint C `22 passed`.
- T16: `artifacts/evidence/T16/junit.xml` (`6 passed`); Checkpoint D `32 passed`.
- T17: `artifacts/evidence/T17/junit.xml` (`8 passed`); integração T04+T17 `12 passed`.
- Integração pré-T18: `artifacts/evidence/pre-T18-full.xml` (`111 passed`).
- T18: `artifacts/evidence/T18/junit.xml` (`7 passed`) e `artifacts/benchmarks/smoke.json` (`6` runs; proxy determinístico; sem claim de superioridade).
- T19 local: `artifacts/evidence/T19/junit.xml` (`129 passed`), validator de source+wheel+sdist e `F-DST-001: PASS`; publicação ainda pendente.

## Bloqueios

Nenhum.
