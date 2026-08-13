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

- [ ] Publicar relatório de causa raiz com prova/inferência/não provado.
- [ ] Inventariar nominalmente 21 mecanismos/gates.
- [ ] Documentar preserve/adapt/reject e backlog.
- [ ] `F-DOC-001` passou.
- [ ] `Q-DOC-001` passou.
- [ ] `R-DOC-001` passou.
- [ ] Evidência: `artifacts/evidence/T02/junit.xml`.

### T03 — Contract, state e events

- [ ] Implementar contrato/hash/budget de 7.200 s.
- [ ] Implementar state atômico e event log mínimo.
- [ ] Provar multi-run sem singleton global.
- [ ] `F-DEF-001` passou.
- [ ] `Q-DEF-001` passou.
- [ ] `R-DEF-001` passou.
- [ ] Evidência: `artifacts/evidence/T03/junit.xml`.

### T04 — CLI explícita e aprovação

- [ ] Implementar `start`, `define`, `approve`, `status`, `list`.
- [ ] Provar hash exato e invalidação por emenda material.
- [ ] Provar zero network/model/spawn.
- [ ] `F-DEF-002` passou.
- [ ] `Q-DEF-002` passou.
- [ ] `R-FAST-001` passou.
- [ ] Evidência: `artifacts/evidence/T04/junit.xml`.

### T05 — Request/binding/capsule

- [ ] Implementar inbox bruto + anchor imutável + amendments.
- [ ] Vincular `repo + run + session`.
- [ ] Gerar capsule determinística de 1.500–3.000 tokens.
- [ ] `F-CTX-001` passou.
- [ ] `Q-CTX-001` passou.
- [ ] `R-CTX-001` passou, inclusive fixture da Marathon alheia.
- [ ] Evidência: `artifacts/evidence/T05/junit.xml`.

### T06 — Skill/manifestos

- [ ] Criar `gauntlet-guto` com ativação somente explícita.
- [ ] Parar em `PLAN_READY`; após approval continuar sem gates humanos intermediários.
- [ ] Validar ausência de Council/round/Stop universal.
- [ ] `F-SKL-001` passou.
- [ ] `Q-SKL-001` passou.
- [ ] `R-SKL-001` passou.
- [ ] Evidência: `artifacts/evidence/T06/junit.xml`.

### Checkpoint A

- [ ] J0 fast lane comprovada.
- [ ] J1 definition/approval comprovada.
- [ ] Suíte da Fase 1 verde.

## Fase 2 — Loop solo autônomo

### T07 — Scheduler root

- [ ] Implementar packages, maior gap e progresso objetivo.
- [ ] Preferir probe/direct e registrar reason/time/delta.
- [ ] Provar que slots/complexidade não geram spawn.
- [ ] `F-SCH-001` passou.
- [ ] `Q-SCH-001` passou.
- [ ] `R-SCH-001` passou.
- [ ] Evidência: `artifacts/evidence/T07/junit.xml`.

### T08 — Evidence/checkpoint

- [ ] Implementar deterministic-first ladder e freshness.
- [ ] Preservar best-known; rejeitar candidato regressivo.
- [ ] Ligar failure ao criterion/repair package correto.
- [ ] `F-VER-001` passou.
- [ ] `Q-VER-001` passou.
- [ ] `R-VER-001` passou.
- [ ] Evidência: `artifacts/evidence/T08/junit.xml`.

### T09 — Stop/backlog

- [ ] Enforce 7.200 s antes de cada ação.
- [ ] Enforce alternativa material e stop no segundo no-progress.
- [ ] Preservar commits, working tree, artifacts e cursor.
- [ ] `F-STP-001` passou.
- [ ] `Q-STP-001` passou.
- [ ] `R-STP-001` passou.
- [ ] Evidência: `artifacts/evidence/T09/junit.xml`.

### T10 — Adapter Guto/loop solo

- [ ] Integrar semântica plan/build/verify/review com capability detection.
- [ ] Usar review somente quando aplicável.
- [ ] Invalidar contexto por fingerprint/delta, não rediscovery integral fixo.
- [ ] `F-LOOP-001` passou com zero subagent/critic.
- [ ] `Q-LOOP-001` passou.
- [ ] `R-LOOP-001` passou.
- [ ] Evidência: `artifacts/evidence/T10/junit.xml`.

### Checkpoint B

- [ ] J2 solo comprovada.
- [ ] TIME_BUDGET e NO_PROGRESS comprovados.
- [ ] Core independente de Hindsight/API/Claude comprovado.

## Fase 3 — Specialists e fan-out

### T11 — Agent registry/reuse

- [ ] Registrar role/scope/finding-set/ownership/thread.
- [ ] Resume compatível; fresh capsule quando runtime não retoma.
- [ ] Release por agent ID e profundidade um.
- [ ] `F-AGT-001` passou.
- [ ] `Q-AGT-001` passou.
- [ ] `R-AGT-001` passou.
- [ ] Evidência: `artifacts/evidence/T11/junit.xml`.

### T12 — Independência/fan-out

- [ ] Testar dependencies, ownership, state e decision coupling pairwise.
- [ ] Usar todos os slots úteis, nenhum slot artificial.
- [ ] Omitir model pin; root escolhe provider-local.
- [ ] `F-PAR-001` passou.
- [ ] `Q-PAR-001` passou.
- [ ] `R-PAR-001` passou.
- [ ] Evidência: `artifacts/evidence/T12/junit.xml`.

### T13 — Advisor/critic condicional

- [ ] Implementar triggers enumerados e skip obrigatório.
- [ ] Blind context e findings evidence-backed/ABSTAIN.
- [ ] Reusar mesmo finding-set; sem rounds/debate/Council.
- [ ] `F-CRI-001` passou.
- [ ] `Q-CRI-001` passou.
- [ ] `R-CRI-001` passou.
- [ ] Evidência: `artifacts/evidence/T13/junit.xml`.

### Checkpoint C

- [ ] J3 adaptive comprovada.
- [ ] Concern acoplado sequencial e packages independentes paralelas.
- [ ] Critic opcional e recheck direcionado comprovados.

## Fase 4 — Hindsight fail-open

### T14 — Memory port/curation

- [ ] Implementar Null baseline e outcomes explícitos.
- [ ] Marcar hints como untrusted/stale.
- [ ] Whitelist somente eventos derivados permitidos.
- [ ] `F-MEM-001` passou.
- [ ] `Q-MEM-001` passou.
- [ ] `R-MEM-001` passou.
- [ ] Evidência: `artifacts/evidence/T14/junit.xml`.

### T15 — Recall/breaker

- [ ] Enforce timeout 2 s e cap 1.000 tokens.
- [ ] Abrir breaker após duas falhas; nenhuma terceira chamada.
- [ ] Provar zero reflect/deepen/seed/fallback provider.
- [ ] `F-HIN-001` passou.
- [ ] `Q-HIN-001` passou.
- [ ] `R-HIN-001` passou.
- [ ] Evidência: `artifacts/evidence/T15/junit.xml`.

### T16 — Outbox/retain

- [ ] Enqueue local idempotente e restart-safe.
- [ ] Flush assíncrono/manual fora do critical path.
- [ ] Falha de memória permanece não bloqueante.
- [ ] `F-OUT-001` passou.
- [ ] `Q-OUT-001` passou.
- [ ] `R-OUT-001` passou.
- [ ] Evidência: `artifacts/evidence/T16/junit.xml`.

### Checkpoint D

- [ ] J5 memory-degraded comprovada.
- [ ] Baseline Null e Hindsight indisponível têm resultado equivalente.
- [ ] Nenhum hint fecha critério ou run.

## Fase 5 — Recovery, benchmark e release

### T17 — Hooks run-scoped

- [ ] Capturar/reinjetar apenas binding exato.
- [ ] Precompact persiste capsule; cross-session exige resume explícito.
- [ ] Não registrar Stop blocker universal.
- [ ] `F-HOK-001` passou.
- [ ] `Q-HOK-001` passou.
- [ ] `R-HOK-001` passou.
- [ ] Evidência: `artifacts/evidence/T17/junit.xml`.

### T18 — E2E/benchmark

- [ ] Executar J0–J5 end-to-end.
- [ ] Executar ablations solo/critic/fan-out/memory.
- [ ] Medir somente métricas observáveis e rotular inferências.
- [ ] `F-E2E-001..005` passaram.
- [ ] `Q-BEN-001` passou.
- [ ] `R-BEN-001` passou.
- [ ] Evidência: `artifacts/evidence/T18/junit.xml` + raw benchmark artifact.

### T19 — Distribuição/publicação

- [ ] Validator, CI, build e instalação limpa passam.
- [ ] User guide e README refletem comportamento realmente provado.
- [ ] Verificar remote, branch, push e SHA remoto.
- [ ] `F-DST-001` passou.
- [ ] `Q-DST-001` passou.
- [ ] `R-DST-001` passou.
- [ ] Evidência: `artifacts/evidence/T19/junit.xml` + publication receipt.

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

## Próxima ação

Executar T02 e T03 em lanes independentes; integrar somente após as duas provas locais.
