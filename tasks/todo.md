# Gauntlet-Guto — checklist executável

**Plan source:** `tasks/plan.md` v1, SHA-256 `d2c46fe1e0acf2e93fbe493ffc633e5e7f005d5b4b1513504f6d9d9d610b7e04`
**Estado:** plano aprovado; execução T01–T19 ativa
**Regra de execução:** depois da aprovação, executar autonomamente por dependência; checkpoint é prova, não nova reunião.

## Gate único de definição

- [x] `PLAN-APPROVAL-001` — usuário aprovou `tasks/plan.md` v1 no SHA-256 `d2c46fe1e0acf2e93fbe493ffc633e5e7f005d5b4b1513504f6d9d9d610b7e04`.

## Fase 1 — Fundação e definição explícita

### T01 — Scaffold, licença e proveniência

- [x] Criar pacote Python 3.11+ sem SDK/API de modelo.
- [x] Registrar MIT, Guto MIT, Orion CC BY-SA e snapshots exatos.
- [x] Ignorar `.gauntlet/`, artifacts e secrets.
- [x] `F-SCA-001` passou.
- [x] `Q-SCA-001` passou.
- [x] `R-SCA-001` passou.
- [x] Evidência: `artifacts/evidence/T01/junit.xml` (`3 passed`, 2026-08-13).

### T02 — Relatório e arquitetura

- [x] Publicar relatório de causa raiz com prova/inferência/não provado.
- [x] Inventariar nominalmente 21 mecanismos/gates.
- [x] Documentar preserve/adapt/reject e backlog.
- [x] `F-DOC-001` passou.
- [x] `Q-DOC-001` passou.
- [x] `R-DOC-001` passou.
- [x] Evidência: `artifacts/evidence/T02/junit.xml` (`3 passed`, 2026-08-13).

### T03 — Contract, state e events

- [x] Implementar contrato/hash/budget de 7.200 s.
- [x] Implementar state atômico e event log mínimo.
- [x] Provar multi-run sem singleton global.
- [x] `F-DEF-001` passou.
- [x] `Q-DEF-001` passou.
- [x] `R-DEF-001` passou.
- [x] Evidência: `artifacts/evidence/T03/junit.xml` (`5 passed`, 2026-08-13).

### T04 — CLI explícita e aprovação

- [x] Implementar `start`, `define`, `approve`, `status`, `list`.
- [x] Provar hash exato e invalidação por emenda material.
- [x] Provar zero network/model/spawn.
- [x] `F-DEF-002` passou.
- [x] `Q-DEF-002` passou.
- [x] `R-FAST-001` passou.
- [x] Evidência: `artifacts/evidence/T04/junit.xml` (`4 passed`, 2026-08-13).

### T05 — Request/binding/capsule

- [x] Implementar inbox bruto + anchor imutável + amendments.
- [x] Vincular `repo + run + session`.
- [x] Gerar capsule determinística com target de 1.500–3.000 tokens e hard cap de 3.000.
- [x] `F-CTX-001` passou.
- [x] `Q-CTX-001` passou.
- [x] `R-CTX-001` passou, inclusive fixture da Marathon alheia.
- [x] Evidência: `artifacts/evidence/T05/junit.xml` (`6 passed`, 2026-08-13).

### T06 — Skill/manifestos

- [x] Criar `gauntlet-guto` com ativação somente explícita.
- [x] Parar em `PLAN_READY`; após approval continuar sem gates humanos intermediários.
- [x] Validar ausência de Council/round/Stop universal.
- [x] `F-SKL-001` passou.
- [x] `Q-SKL-001` passou.
- [x] `R-SKL-001` passou.
- [x] Evidência: `artifacts/evidence/T06/junit.xml` (`3 passed`, 2026-08-13).

### Checkpoint A

- [x] J0 fast lane comprovada sob a emenda D22: o command hook local roda porque
  o Codex não suporta matcher de `UserPromptSubmit`, mas produz zero state,
  ativação, output, network, model, spawn ou critic; B28 registra o zero-processo
  dependente da plataforma.
- [x] J1 definition/approval comprovada.
- [x] Suíte da Fase 1 verde (`24 passed`, `artifacts/evidence/checkpoint-A.xml`).

## Fase 2 — Loop solo autônomo

### T07 — Scheduler root

- [x] Implementar packages, maior gap e progresso objetivo.
- [x] Preferir probe/direct e registrar reason/time/delta.
- [x] Provar que slots/complexidade não geram spawn.
- [x] `F-SCH-001` passou.
- [x] `Q-SCH-001` passou.
- [x] `R-SCH-001` passou.
- [x] Evidência: `artifacts/evidence/T07/junit.xml` (`7 passed`, 2026-08-13).

### T08 — Evidence/checkpoint

- [x] Implementar deterministic-first ladder e freshness.
- [x] Preservar best-known; rejeitar candidato regressivo.
- [x] Ligar failure ao criterion/repair package correto.
- [x] `F-VER-001` passou.
- [x] `Q-VER-001` passou.
- [x] `R-VER-001` passou.
- [x] Evidência: `artifacts/evidence/T08/junit.xml` (`6 passed`, 2026-08-13).

### T09 — Stop/backlog

- [x] Enforce 7.200 s antes de cada ação.
- [x] Enforce alternativa material e stop no segundo no-progress.
- [x] Preservar commits, working tree, artifacts e cursor.
- [x] `F-STP-001` passou.
- [x] `Q-STP-001` passou.
- [x] `R-STP-001` passou.
- [x] Evidência: `artifacts/evidence/T09/junit.xml` (`7 passed`, 2026-08-13).

### T10 — Adapter Guto/loop solo

- [x] Integrar semântica plan/build/verify/review com capability detection.
- [x] Usar review somente quando aplicável.
- [x] Invalidar contexto por fingerprint/delta, não rediscovery integral fixo.
- [x] `F-LOOP-001` passou com zero subagent/critic.
- [x] `Q-LOOP-001` passou.
- [x] `R-LOOP-001` passou.
- [x] Evidência: `artifacts/evidence/T10/junit.xml` (`5 passed`, 2026-08-13).

### Checkpoint B

- [x] J2 solo comprovada.
- [x] TIME_BUDGET e NO_PROGRESS comprovados.
- [x] Core independente de Hindsight/API/Claude comprovado (`25 passed`, `artifacts/evidence/checkpoint-B.xml`).

## Fase 3 — Specialists e fan-out

### T11 — Agent registry/reuse

- [x] Registrar role/scope/finding-set/ownership/thread.
- [x] Resume compatível; fresh capsule quando runtime não retoma.
- [x] Release por agent ID e profundidade um.
- [x] `F-AGT-001` passou.
- [x] `Q-AGT-001` passou.
- [x] `R-AGT-001` passou.
- [x] Evidência: `artifacts/evidence/T11/junit.xml` (`5 passed`, 2026-08-13).

### T12 — Independência/fan-out

- [x] Testar dependencies, ownership, state e decision coupling pairwise.
- [x] Usar todos os slots úteis, nenhum slot artificial.
- [x] Omitir model pin; root escolhe provider-local.
- [x] `F-PAR-001` passou.
- [x] `Q-PAR-001` passou.
- [x] `R-PAR-001` passou.
- [x] Evidência: `artifacts/evidence/T12/junit.xml` (`7 passed`, 2026-08-13).

### T13 — Advisor/critic condicional

- [x] Implementar triggers enumerados e skip obrigatório.
- [x] Blind context e findings evidence-backed/ABSTAIN.
- [x] Reusar mesmo finding-set; sem rounds/debate/Council.
- [x] `F-CRI-001` passou.
- [x] `Q-CRI-001` passou.
- [x] `R-CRI-001` passou.
- [x] Evidência: `artifacts/evidence/T13/junit.xml` (`10 passed`, 2026-08-13).

### Checkpoint C

- [x] J3 adaptive comprovada no core determinístico.
- [x] Concern acoplado sequencial e packages independentes paralelas.
- [x] Critic opcional e recheck direcionado comprovados (`22 passed`, `artifacts/evidence/checkpoint-C.xml`).

## Fase 4 — Hindsight fail-open

### T14 — Memory port/curation

- [x] Implementar Null baseline e outcomes explícitos.
- [x] Marcar hints como untrusted/stale.
- [x] Whitelist somente eventos derivados permitidos.
- [x] `F-MEM-001` passou.
- [x] `Q-MEM-001` passou.
- [x] `R-MEM-001` passou.
- [x] Evidência: `artifacts/evidence/T14/junit.xml` (`15 passed`, 2026-08-13).

### T15 — Recall/breaker

- [x] Enforce timeout 2 s e cap conservador equivalente a no máximo 1.000 tokens.
- [x] Abrir breaker após duas falhas; nenhuma terceira chamada.
- [x] Provar zero reflect/deepen/seed/fallback provider.
- [x] `F-HIN-001` passou.
- [x] `Q-HIN-001` passou.
- [x] `R-HIN-001` passou.
- [x] Evidência: `artifacts/evidence/T15/junit.xml` (`11 passed`, 2026-08-13).

### T16 — Outbox/retain

- [x] Enqueue local idempotente e restart-safe.
- [x] Flush assíncrono/manual fora do critical path.
- [x] Falha de memória permanece não bloqueante.
- [x] `F-OUT-001` passou.
- [x] `Q-OUT-001` passou.
- [x] `R-OUT-001` passou.
- [x] Evidência: `artifacts/evidence/T16/junit.xml` (`6 passed`, 2026-08-13).

### Checkpoint D

- [x] J5 memory-degraded comprovada no core determinístico.
- [x] Baseline Null e Hindsight indisponível têm resultado equivalente.
- [x] Nenhum hint fecha critério ou run (`32 passed`, `artifacts/evidence/checkpoint-D.xml`).

## Fase 5 — Recovery, benchmark e release

### T17 — Hooks run-scoped

- [x] Capturar/reinjetar apenas binding exato.
- [x] Precompact persiste capsule; cross-session exige resume explícito.
- [x] Não registrar Stop blocker universal.
- [x] `F-HOK-001` passou.
- [x] `Q-HOK-001` passou.
- [x] `R-HOK-001` passou.
- [x] Evidência: `artifacts/evidence/T17/junit.xml` (`8 passed`, 2026-08-13); integração T04+T17 `12 passed`.

### T18 — E2E/benchmark

- [x] Executar J0–J5 end-to-end.
- [x] Executar ablations solo/critic/fan-out/memory.
- [x] Medir somente métricas observáveis e rotular inferências.
- [x] `F-E2E-001..005` passaram.
- [x] `Q-BEN-001` passou.
- [x] `R-BEN-001` passou.
- [x] Evidência: `artifacts/evidence/T18/junit.xml` (`7 passed`) + `artifacts/benchmarks/smoke.json` (`6` runs, `3` ablations, `billing_tokens=null`).

### T19 — Distribuição/publicação

- [x] Validator, build, instalação limpa e suíte local equivalente ao workflow passam; CI hospedada continua bloqueada externamente por billing (B16), sem runner iniciado.
- [x] User guide e README refletem comportamento realmente provado.
- [ ] Verificar remote, branch, push e SHA remoto.
- [x] `F-DST-001` passou.
- [x] `Q-DST-001` passou.
- [x] `R-DST-001` passou.
- [x] Evidência local corrente: `231 passed` + validator source/archives + clean-install `F-DST-001: PASS`.

### Checkpoint E

- [ ] Todos os acceptance criteria executáveis estão fechados.
- [ ] Nenhum item parcial foi contado como concluído.
- [ ] Relatório final separa prova, inferência e backlog.
- [ ] Publicação remota verificada por SHA.

## Backlog pós-MVP — não bloquear o core

- [ ] `BL-CLAUDE-001` — adapter Claude provider-local, sem API paga e sem fallback a partir do Codex.
- [ ] `BL-HIN-001` — avaliar mental models/reflect somente se recall factual não bastar no piloto.
- [ ] `BL-API-001` — Agents SDK/Responses API/prompt caching explícito apenas se houver decisão futura de pagar API.
- [ ] `BL-EVAL-001` — piloto de 20 tarefas reais estratificadas antes de claims de eficiência.
- [ ] `BL-DRIFT-*` — todo drift não bloqueante com evidência, prioridade e condição de retomada.
- [ ] `BL-DRIFT-015` — publicar amendment de contract+state como geração crash-consistent; mismatch atual é detectável e está registrado em `docs/backlog.md:B15`.

## Próxima ação

Publicar `main` e conferir o SHA remoto.
