# Plano de implementação: Gauntlet-Guto

**Versão do plano:** 1
**Status:** `PLAN_READY` — aguardando aprovação humana desta versão
**Data:** 2026-08-13
**Repositório:** `gutocarollo/gauntlet-guto`
**Escopo desta fase:** planejamento somente; nenhum runtime foi implementado

## 1. Veredito e encerramento da clarificação

Não resta dúvida material que justifique novas perguntas antes do plano. A entrevista encerra em **24 decisões**, porque a emenda mais recente do usuário substituiu expressamente a meta anterior de 50 quando não houvesse mais ambiguidade real. D24 foi decidida como **A: ativação exclusivamente explícita**.

As escolhas não respondidas nominalmente pelo usuário foram fechadas abaixo como decisões técnicas reversíveis. Elas não alteram objetivo, autonomia, orçamento, provedor, critérios de aceitação ou fronteira destrutiva; se evidência de implementação as derrubar, viram emenda versionada ou backlog, sem reabrir discovery amplo.

## 2. Norte, estado inicial e estado final

**NORTE-MACRO:** criar um plugin Codex-first, provider-neutral no contrato, que só entra em modo Gauntlet mediante invocação explícita; congela objetivo, critérios, evidências e fronteiras com uma aprovação humana; depois executa autonomamente por até duas horas, usando o menor conjunto útil de skills, agentes e verificadores, sem Council obrigatório nem loops fixos.

**START observável:** o remoto público existe, mas está vazio; não há commit, branch publicada, runtime, skill, teste ou documentação no `gauntlet-guto`.

**GOAL observável:** uma instalação do plugin permite completar, com provas reproduzíveis, cinco jornadas:

1. prompt comum não ativa nem carrega o Gauntlet;
2. invocação explícita cria definição versionada e aguarda uma única aprovação;
3. após aprovação, uma tarefa simples pode terminar sem subagent e sem critic;
4. tarefas realmente independentes podem usar toda a concorrência disponível, reutilizando threads compatíveis e verificando deterministicamente antes de julgar;
5. orçamento, ausência de progresso, compactação, falha do Hindsight ou decisão nova encerram/pausam honestamente, preservando trabalho, evidências e backlog.

## 3. Base de evidência congelada para o plano

| Fonte | Snapshot/medição usada | Consequência no plano |
|---|---|---|
| `guto-skills` | commit `6e8f0c7840cc0919e4ffb76bd250f039747e2b34`; fluxo atual para após cada fase e nenhuma fase chama a próxima | reutilizar contratos de planejamento, build, verify e review, mas remover os checkpoints humanos intermediários quando a execução Gauntlet já estiver aprovada |
| `orions-belt` | commit `4b1ee8a8a6a6c7fb2e5916640bbae191349a3558`; working tree local contém mudanças alheias | usar somente comportamento e código confirmado no commit como referência; não copiar mudanças locais |
| Incidente Orion | janela principal de 14h08, janela total de 20h32, 258,7 milhões de tokens cumulativos e cerca de 98% do input cacheado; quota máxima encontrada nos traces: 69% | não afirmar que faltou cache nem que o Council isolado zerou a assinatura; atacar chamadas/contexto/reentradas e medir por uso real |
| Hooks Tengwar/Orion | 23 registros, 21 mecanismos lógicos; no-op medido em aproximadamente 1,86 s no SessionStart, 0,32 s por prompt e 1,23 s no Stop sem Hindsight | scripts locais não explicam milhões de tokens; o problema é o trabalho LLM que hooks e estados universais induzem |
| Anthropic harness | agente solo: 20 min/US$9; harness planner+builder+evaluator: 6 h/US$200; revisão posterior removeu sprints e reduziu evaluator | não instalar evaluator, sprint ou review como etapa obrigatória |
| Anthropic multi-agent | multi-agent usou aproximadamente 15× os tokens de chat; coding possui menos paralelismo real que pesquisa breadth-first | slots disponíveis não são motivo de spawn; paralelismo exige independência real |
| Claude-of-Duty | três ondas de seis agentes: `+0,46`, defeitos `60→47→66`; uma passagem com owner sequencial: `+1,00`, defeitos `66→26` | concern acoplado tem owner único; critic precisa validar causalmente o diagnóstico |
| Hindsight local | MCP ativo em `127.0.0.1:8898`, 32 ferramentas e zero banks; retain p95 observado ~2,56 s, reflect falho ~25 s e um deepen ~49m43 s | Hindsight é memória derivada, opcional e fail-open; nenhum seed/reflect/deepen no caminho crítico |
| Codex nativo | custom agents e subagents existem na assinatura; model/effort podem ser escolhidos, mas Claude não é modelo nativo do Codex | roteamento dinâmico somente entre modelos disponíveis no provedor atual; Claude fica em backlog explícito |

Fontes públicas principais: [Gauntlet Loop original](https://somethingbig.ai/gauntlet-loop), [Prompt Index — Objective, Metric, Boundary](https://www.thepromptindex.com/ai-loop-engineering-gauntlet-loop-guide.html#three-elements), [OpenAI — Codex subagents](https://developers.openai.com/codex/subagents), [OpenAI — agent loop e caching por prefixo](https://openai.com/index/unrolling-the-codex-agent-loop/), [Anthropic — long-running harness](https://www.anthropic.com/engineering/harness-design-long-running-apps), [Anthropic — multi-agent research](https://www.anthropic.com/engineering/multi-agent-research-system), [Anthropic — agent evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents), [Hindsight — recall versus reflect](https://hindsight.vectorize.io/blog/2026/07/24/recall-vs-reflect).

## 4. Decisões consolidadas

### 4.1 Confirmadas diretamente pelo usuário

| Decisão | Contrato adotado |
|---|---|
| D2 | execução cotidiana por assinatura; única integração paga/API permitida é o MCP Hindsight já existente |
| D3 | core provider-neutral, Codex primeiro; adapter Claude é backlog explícito |
| D4/D23 | autonomia ampla após aprovação; uma fronteira simples: não apagar commits, trabalho existente, árvore ou repositório |
| D8 | hard budget padrão de duas horas; não usar “mutação” na UX, usar “tentativa de melhoria” |
| D12 | o root escolhe dinamicamente o próximo modelo disponível no mesmo provedor; Codex não chama Claude |
| D14 | usar toda concorrência disponível **somente** para pacotes independentes; capacidade ociosa não cria trabalho |
| D17 | registry multi-run com isolamento; nunca singleton global que captura outra sessão |
| D18 | preservar apenas capacidades úteis dos gates, perfiladas por run/risco; remover Council e Stop universais |
| D19 | eficiência será validada empiricamente no uso por assinatura; não fingir telemetria de billing API |
| D20 | Orion é do usuário e pode ser usado; ainda assim, manter proveniência e não importar o harness pesado por inércia |
| D21 | remoto público já criado em `https://github.com/gutocarollo/gauntlet-guto` |
| D22 | manter a lógica vencedora de pedidos: inbox local integral, âncora isolada por run e Hindsight apenas derivado |
| D24 | Gauntlet entra **somente** por invocação explícita; nenhum convite ou autoativação heurística |

### 4.2 Defaults técnicos reversíveis

| Tema | Default | Condição de reversão |
|---|---|---|
| relação com `guto-skills` | core independente com adapter que usa `guto-*` quando disponíveis | tornar dependência obrigatória somente se o fallback interno duplicar materialmente os contratos e os testes mostrarem pior manutenção |
| drift de plano | detalhe técnico reversível gera emenda versionada; objetivo, critérios, fronteiras ou budget exigem nova aprovação | nenhuma; é proteção do estimand |
| formato canônico | JSON estruturado como autoridade, visão Markdown para leitura e pedido verbatim separado | trocar formato somente se ergonomia real justificar a dependência/complexidade extra |
| aceitação | hard gates nunca podem regredir; score/rubrica apenas para eixo subjetivo | usar só pass/fail quando todos os critérios forem determinísticos |
| progresso | primeira repetição sem delta exige uma rota materialmente diferente; segunda repetição encerra como `NO_PROGRESS` | calibrar após dogfood, sem criar rodadas fixas |
| critic | separado do builder, condicional; reusar no mesmo finding-set e abrir fresh context apenas para independência material | abrir segundo critic somente para alto risco, conflito concreto ou ancoragem comprovada |
| checkpoint Git | checkpoint quando um critério aceito vira best-known, não por toda edição/teste | tarefa trivial pode ter um único commit final; migração perigosa pode exigir granularidade maior |
| contexto | prefixo estável pequeno + capsule/deltas + hydration por path/hash | ampliar capsule quando teste provar omissão material; nunca reinjetar transcript inteiro por padrão |
| implementação | Python 3.11+ com núcleo stdlib e pytest; CLI determinística não chama modelos | mudar linguagem apenas se uma capability nativa do runtime exigir e o delta compensar a perda de reuso do Orion |
| licença | implementação nova MIT, com atribuição/proveniência de ideias e material vendorizado | qualquer cópia CC BY-SA entra como componente separado e mantém sua licença; não contaminar silenciosamente o core |

## 5. Arquitetura-alvo mínima

O produto tem duas camadas, deliberadamente separadas:

1. **Skill Codex nativa:** é invocada explicitamente, usa a assinatura e as ferramentas/subagents nativos. Ela conduz definição, execução e retomada.
2. **Control plane local determinístico:** CLI Python pequena que persiste contrato, estado, eventos, evidências, agents e orçamento. Ela **não** chama OpenAI, Anthropic ou qualquer model API.

```text
prompt comum ──────────────────────────────> fluxo normal, custo Gauntlet = zero

invocação explícita de gauntlet-guto
        │
        ▼
 DEFINE: pedido verbatim + objective + criteria + boundaries
        │
        └── aprovação humana do hash exato (único gate obrigatório)
                         │
                         ▼
                    SCHEDULE
                   /    |     \
              PROBE   WORK   FINALIZE
                       │
                       ▼
                    VERIFY ── hard fail claro ──> repair package
                       │
               risco/subjetividade?
                  não /       \ sim
                     /         ▼
                 SCHEDULE    CRITIC condicional
                               │
                               └──────────────> SCHEDULE
```

O ciclo pode atravessar `SCHEDULE → WORK → VERIFY → SCHEDULE → FINALIZE` com **zero subagents e zero critics**. Essa propriedade é um acceptance criterion central: sem ela, o projeto apenas renomearia o Council.

### 5.1 Estado durável

```text
.gauntlet/
├── inbox/                       # pedidos brutos locais, append-only
├── bindings/                    # repo + run + session; nunca global implícito
└── runs/<run-id>/
    ├── request.md               # pedido original verbatim
    ├── contract.json            # objetivo, critérios, fronteiras, aprovação
    ├── plan.md                  # visão humana derivada
    ├── state.json               # best-known, gap, budget, backlog, próxima ação
    ├── events.jsonl             # eventos mínimos append-only
    ├── evidence.json            # manifest atual por critério/revisão
    ├── capsule.md               # contexto curto para retomada
    └── artifacts/               # referências e provas; não transcript indiscriminado
```

Eventos mínimos: `RUN_CREATED`, `PLAN_APPROVED`, `PACKAGE_SELECTED`, `ATTEMPT_RECORDED`, `EVIDENCE_RECORDED`, `CANDIDATE_ACCEPTED`, `CANDIDATE_REJECTED`, `BACKLOG_ADDED`, `RUN_PAUSED`, `RUN_FINALIZED`. Não existe engine genérico de grafo, edge scoring, round counter de reviewer ou recibo por linha de código.

### 5.2 Scheduler

A cada passo, o root existente decide sem spawnar um “router agent”:

1. deadline/no-progress/boundary;
2. próximo critério ainda não satisfeito e maior gap comprovado;
3. `PROBE` determinístico antes de model work quando possível;
4. execução direta para pacote pequeno/acoplado;
5. `RESUME` de thread compatível antes de `SPAWN`;
6. fan-out somente quando dependências e ownership são disjuntos e o ganho de wall time supera spawn+join;
7. verificação concreta;
8. critic apenas se um trigger permitido existir.

Compatibilidade de thread exige mesma run, versão do contrato, role, subset de critérios, família de artefato e finding-set. ID de sessão antigo é histórico, não promessa de resume cross-session; se o runtime não puder retomar, abre thread nova com capsule curta.

### 5.3 Verifier ladder

```text
test/lint/typecheck/query/artefato
             ↓
browser/runtime evidence, quando aplicável
             ↓
critic LLM somente para subjetividade, risco, conflito ou falha persistente
```

Prosa do builder nunca converte hard failure em `PASS`. Evidência precisa carregar comando/observação, revisão do input, timestamp e artifact reference. Candidato novo só substitui best-known se todos os hard gates aplicáveis continuarem verdes.

### 5.4 Specialists, advisors e models

- `scout`: read-only, descoberta factual estreita;
- `advisor`: read-only, trade-offs não vinculantes;
- `builder`: único writer do pacote/ownership;
- `critic`: read-only, rubrica e evidência;
- `root`: único roteador, sintetizador e decisor.

Os TOMLs não fixam modelo. O root escolhe entre os modelos disponíveis na assinatura/provider atual. Nenhum child spawna child; profundidade um é verificada pelo dispatcher, pois a configuração pública atual do Codex documenta concorrência, mas não um `max_depth` confiável.

### 5.5 Hindsight

Request ledger, contrato, state e evidence são autoridades. Hindsight fornece apenas hints históricos não confiáveis:

- recall hard timeout: 2 s;
- duas falhas consecutivas: circuit breaker aberto pelo restante da run;
- retain somente via outbox idempotente, fora do caminho crítico;
- eventos permitidos: plano aprovado, checkpoint aceito, aprendizado causal novo, correção e resumo final;
- proibidos: transcript integral, system prompt, tool dump, diffs/logs completos, autoSeed, autoReflect, deepen e fallback Claude;
- verifier não importa nem consulta provider de memória.

## 6. Jornadas e grafo de dependências

| Jornada | Caminho completo START→GOAL | Falha/saída honesta |
|---|---|---|
| J0 Fast lane | prompt comum → runtime não carregado → resposta normal | nenhuma run é criada |
| J1 Definition | invocação explícita → request anchor → draft → critérios → hash → aprovação | decisão material pendente mantém `DRAFT` |
| J2 Solo | approved → schedule → direct work → deterministic verify → checkpoint → finalize | hard failure cria repair package; budget/no-progress preserva partial |
| J3 Adaptive | approved → packages independentes → spawn/resume → join → verify → critic condicional → targeted repair/recheck → finalize | conflito de ownership força sequência; critic pode `ABSTAIN` |
| J4 Recovery | active → precompact capsule → mesma session/run reinjetada ou resume explícito → próxima ação | run estrangeira nunca é escolhida/bloqueia |
| J5 Memory degraded | active → recall timeout/falha → empty hints → execução normal → outbox pendente | Hindsight vira telemetria/backlog, nunca failure da run |

```text
T01 ─┬─> T02
     └─> T03 ─┬─> T04 ─┐
              ├─> T05 ─┼─> T06  [J1]
              └─> T07 ─> T08 ─> T09 ─> T10  [J2]
                                      ├─> T11 ─> T12 ─> T13  [J3]
                                      ├─> T14 ─> T15 ─> T16  [J5]
                          T05 ────────> T17                 [J4]
              T06+T10+T13+T16+T17 ──> T18 ─> T19
```

T02 pode avançar em paralelo com T03 depois de T01. T11 e T14 podem avançar em paralelo após T10, porque agent registry e memory port não compartilham estado mutável; T12/T13 e T15/T16 permanecem sequenciais dentro de cada lane. O join ocorre antes de T18.

## 7. Plano de tarefas

Todos os comandos de verificação devem rodar a partir da raiz do `gauntlet-guto`. Cada test ID será o nome de um teste executável; JUnit fica em `artifacts/evidence/<task>/junit.xml`. Um item parcial conta como aberto.

### Fase 1 — Fundação e definição explícita

**NORTE-MACRO:** tornar o contrato humano aprovado uma fronteira única e reproduzível.
**START:** repositório vazio.
**GOAL:** J0 e J1 passam; prompt comum não entra no Gauntlet e uma invocação explícita chega a `ACTIVE` somente após aprovação do hash.
**EDGE DA FASE:** repositório vazio → definição explicitamente ativada, persistida e aprovada.
**DELIVERABLE DA FASE:** plugin descobrível, contract store, request binding e E2E de definição.

#### T01 — Scaffold Python mínimo, licença e proveniência

**Edge:** vazio → pacote importável e identidade de distribuição.
**Deliverable:** esqueleto Python 3.11+, MIT e inventário das fontes reutilizadas.

**Acceptance criteria:**

- [ ] `pyproject.toml` expõe o pacote `gauntlet-guto` sem SDK de modelo/API.
- [ ] licença e `PROVENANCE.json` distinguem código novo, Guto MIT e referências Orion CC BY-SA.
- [ ] estado runtime, artifacts e credenciais ficam fora do Git por padrão.

**Test IDs e prova:**

- `F-SCA-001`: `python3 -c "import gauntlet_guto"` após instalação editable.
- `Q-SCA-001`: metadata e provenance parseiam sem warning.
- `R-SCA-001`: dependency scan não encontra OpenAI/Anthropic/Agents SDK no core.
- Comando: `python3 -m pip install -e '.[dev]' && python3 -m pytest -q tests/contract/test_scaffold.py --junitxml=artifacts/evidence/T01/junit.xml`.

**Dependencies:** nenhuma.
**Files likely touched:** `pyproject.toml`, `.gitignore`, `LICENSE`, `PROVENANCE.json`, `src/gauntlet_guto/__init__.py`.
**Estimated scope:** M, 5 arquivos.

#### T02 — Relatório de causa raiz, arquitetura e backlog

**Edge:** evidência dispersa → diagnóstico público auditável.
**Deliverable:** relatório completo separando prova, inferência, limites e decisão técnica, inclusive auditoria nominal dos 21 mecanismos de gate.

**Acceptance criteria:**

- [ ] métricas Orion, Anthropic, OpenAI, Gauntlet e Hindsight possuem fonte e ressalvas; nenhum dado adjacente vira causalidade.
- [ ] relatório explica o que preservar, adaptar e rejeitar de Orion, Marathon e Guto, gate por gate.
- [ ] backlog declara Claude adapter, billing impreciso por assinatura, mental models/reflect e qualquer drift não executado no MVP.

**Test IDs e prova:**

- `F-DOC-001`: todas as 24 decisões e todos os 21 mecanismos auditados aparecem nominalmente.
- `Q-DOC-001`: toda afirmação quantitativa possui link/localizador e rótulo `provado|inferido|não provado`.
- `R-DOC-001`: docs não afirmam “cache ausente”, “Gauntlet perfeito” ou “Council sozinho zerou 100%”.
- Comando: `python3 -m pytest -q tests/contract/test_docs.py --junitxml=artifacts/evidence/T02/junit.xml`.

**Dependencies:** T01.
**Files likely touched:** `README.md`, `docs/audit/orions-belt-root-cause.md`, `docs/architecture/runtime.md`, `docs/backlog.md`, `tests/contract/test_docs.py`.
**Estimated scope:** M, 5 arquivos.

#### T03 — Run contract, store atômico e event log mínimo

**Edge:** pedido sem estado → `DRAFT` persistente e replayável.
**Deliverable:** tipos `RunContract`, `RunState`, `Event` e armazenamento por `run_id`, sem engine genérico de grafo.

**Acceptance criteria:**

- [ ] contrato contém pedido verbatim, objective, criteria/proof contracts, boundaries, budget de 7.200 s, versão e hash.
- [ ] state é escrito atomicamente e `events.jsonl` rejeita gap, collision e cross-run event.
- [ ] múltiplas runs coexistem no mesmo repo sem singleton `ACTIVE` global.

**Test IDs e prova:**

- `F-DEF-001`: criar duas drafts produz dois diretórios e estados independentes.
- `Q-DEF-001`: canonical JSON gera o mesmo hash para conteúdo semanticamente igual.
- `R-DEF-001`: event de outra run/session é rejeitado sem alterar arquivos existentes.
- Comando: `python3 -m pytest -q tests/unit/test_contracts.py tests/unit/test_store.py --junitxml=artifacts/evidence/T03/junit.xml`.

**Dependencies:** T01.
**Files likely touched:** `src/gauntlet_guto/contracts.py`, `src/gauntlet_guto/events.py`, `src/gauntlet_guto/store.py`, `tests/unit/test_contracts.py`, `tests/unit/test_store.py`.
**Estimated scope:** M, 5 arquivos.

#### T04 — CLI de ativação explícita, definição e aprovação

**Edge:** `DRAFT` → aprovação humana do hash exato → `ACTIVE`.
**Deliverable:** comandos `start`, `define`, `approve`, `status` e `list`.

**Acceptance criteria:**

- [ ] somente `start` explícito cria run; importar pacote ou executar prompt comum não cria arquivo/processo.
- [ ] `approve` exige hash da versão atual e critérios com proof contract; edição material invalida aprovação.
- [ ] CLI não chama modelo, não spawna agente e não acessa rede.

**Test IDs e prova:**

- `F-DEF-002`: start→define→approve leva a `ACTIVE` com `approved_at` e hash corretos.
- `Q-DEF-002`: mensagens de erro nomeiam campo/critério e próxima ação, sem sentinel frágil.
- `R-FAST-001`: `python3 -m gauntlet_guto status` sem invocação retorna “no runs” e zero side effects.
- Comando: `python3 -m pytest -q tests/functional/test_definition_cli.py tests/regression/test_fast_lane.py --junitxml=artifacts/evidence/T04/junit.xml`.

**Dependencies:** T03.
**Files likely touched:** `src/gauntlet_guto/cli.py`, `src/gauntlet_guto/__main__.py`, `schemas/run.schema.json`, `tests/functional/test_definition_cli.py`, `tests/regression/test_fast_lane.py`.
**Estimated scope:** M, 5 arquivos.

#### T05 — Request inbox, binding e context capsule isolados

**Edge:** run ativa → contexto recuperável sem contaminação entre tarefas.
**Deliverable:** captura bruta local, âncora imutável e binding `repo_identity + run_id + session_id`.

**Acceptance criteria:**

- [ ] cada prompt relevante é anexado ao inbox; a âncora inicial não é substituída por emenda ou resumo.
- [ ] capsule inclui contrato/hash, estado, decisions, evidence refs, gaps e next action, com target de 1.500–3.000 tokens.
- [ ] sessão/run/repo não correspondente retorna no-op; nunca escolhe “a run mais recente” global.

**Test IDs e prova:**

- `F-CTX-001`: compact→hydrate da mesma identidade recupera objective, next action e critérios.
- `Q-CTX-001`: capsule é determinística, limitada e aponta para artefatos volumosos por referência.
- `R-CTX-001`: a fixture `guide-visual-corrections-round2` não é injetada nem bloqueia outra run.
- Comando: `python3 -m pytest -q tests/unit/test_capsule.py tests/regression/test_run_isolation.py --junitxml=artifacts/evidence/T05/junit.xml`.

**Dependencies:** T03.
**Files likely touched:** `src/gauntlet_guto/request_ledger.py`, `src/gauntlet_guto/binding.py`, `src/gauntlet_guto/capsule.py`, `tests/unit/test_capsule.py`, `tests/regression/test_run_isolation.py`.
**Estimated scope:** M, 5 arquivos.

#### T06 — Skill explícita e manifestos Codex-first

**Edge:** capability local → invocação explícita da jornada J1.
**Deliverable:** uma skill principal `gauntlet-guto`; sem auto-trigger, Council ou prompt global.

**Acceptance criteria:**

- [ ] skill exige ativação explícita e para em `PLAN_READY` antes de qualquer implementação.
- [ ] depois de aprovação, o contrato autoriza continuidade automática sem gates humanos por fase.
- [ ] manifestos não anunciam Claude, API routing, autoactivation ou capabilities ainda não provadas.

**Test IDs e prova:**

- `F-SKL-001`: fixture de invocação explícita segue J1; fixture de prompt comum não referencia CLI/runtime.
- `Q-SKL-001`: skill cabe em contexto pequeno e aponta detalhes para references/scripts, não repete políticas.
- `R-SKL-001`: busca estrutural confirma ausência de Council, review rounds e Stop universal.
- Comando: `python3 -m pytest -q tests/contract/test_skill_activation.py --junitxml=artifacts/evidence/T06/junit.xml`.

**Dependencies:** T04 e T05.
**Files likely touched:** `skills/gauntlet-guto/SKILL.md`, `skills/gauntlet-guto/references/definition.md`, `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `tests/contract/test_skill_activation.py`.
**Estimated scope:** M, 5 arquivos.

### Checkpoint A — Definição

- [ ] `F/Q/R-SCA-*`, `F/Q/R-DOC-*`, `F/Q/R-DEF-*`, `F/Q/R-CTX-*` e `F/Q/R-SKL-*` passaram.
- [ ] J0 prova zero criação de run/spawn/hook para prompt comum.
- [ ] J1 prova uma única aprovação humana do hash exato.
- [ ] A partir deste checkpoint, a execução segue sem novos checkpoints humanos, salvo mudança material/boundary.

### Fase 2 — Loop solo autônomo

**NORTE-MACRO:** provar que o Gauntlet agrega persistência e evidência sem exigir swarm ou evaluator.
**START:** contrato aprovado e persistente.
**GOAL:** J2 termina uma tarefa com zero subagents e zero critics ou encerra honestamente por budget/no-progress.
**EDGE DA FASE:** contrato `ACTIVE` → candidato comprovado ou saída parcial recuperável.
**DELIVERABLE DA FASE:** scheduler solo, evidence ladder, checkpoint, stop controller e adapter Guto.

#### T07 — Work packages, progresso objetivo e scheduler root

**Edge:** `ACTIVE` → próximo pacote/ação de maior valor comprovável.
**Deliverable:** scheduler puro com `PROBE`, `DIRECT`, `RESUME`, `SPAWN`, `VERIFY`, `CRITIC`, `FINALIZE` como decisões, não nós obrigatórios.

**Acceptance criteria:**

- [ ] uma única package pronta escolhe `PROBE` ou `DIRECT`, nunca fan-out por complexidade abstrata.
- [ ] seleção prioriza hard gap/critério e registra razão, tempo restante e delta esperado.
- [ ] progresso conta somente package/criterion/evidence/artifact/blocker novo; tool calls e prosa não contam.

**Test IDs e prova:**

- `F-SCH-001`: package pequena escolhe direct e chega a verify sem spawn.
- `Q-SCH-001`: decisão é determinística para o mesmo state/clock.
- `R-SCH-001`: slots livres, risco baixo ou palavra “complexo” não criam Council/critic.
- Comando: `python3 -m pytest -q tests/unit/test_scheduler.py tests/regression/test_no_council.py --junitxml=artifacts/evidence/T07/junit.xml`.

**Dependencies:** T03.
**Files likely touched:** `src/gauntlet_guto/packages.py`, `src/gauntlet_guto/scheduler.py`, `src/gauntlet_guto/progress.py`, `tests/unit/test_scheduler.py`, `tests/regression/test_no_council.py`.
**Estimated scope:** M, 5 arquivos.

#### T08 — Evidence ladder e best-known checkpoint

**Edge:** work result → prova atual → aceitar/rejeitar candidato.
**Deliverable:** runner de commands/queries/artifacts, evidence manifest e checkpoint por critério aceito.

**Acceptance criteria:**

- [ ] verificadores determinísticos rodam antes de qualquer critic e guardam input revision, timestamp, status e artifact ref.
- [ ] hard failure não pode ser sobrescrito por parecer LLM; candidato regressivo não substitui best-known.
- [ ] critérios subjetivos declaram rubrica/referência e ficam pendentes até avaliação aplicável.

**Test IDs e prova:**

- `F-VER-001`: pass atual fecha critério; failure cria repair package ligado ao ID correto.
- `Q-VER-001`: manifest valida freshness e não aceita prosa sem artefato como evidência.
- `R-VER-001`: evidência antiga ou de outra revision não finaliza a run.
- Comando: `python3 -m pytest -q tests/unit/test_evidence.py tests/functional/test_checkpoint.py --junitxml=artifacts/evidence/T08/junit.xml`.

**Dependencies:** T07.
**Files likely touched:** `src/gauntlet_guto/evidence.py`, `src/gauntlet_guto/checkpoint.py`, `schemas/evidence.schema.json`, `tests/unit/test_evidence.py`, `tests/functional/test_checkpoint.py`.
**Estimated scope:** M, 5 arquivos.

#### T09 — Deadline, no-progress, backlog e finalização

**Edge:** loop ativo → `SATISFIED|PARTIAL|STOPPED` com cursor e evidência.
**Deliverable:** clock injetável, hard limit de 7.200 s, uma rota alternativa material e backlog explícito.

**Acceptance criteria:**

- [ ] deadline é verificado antes de cada ação; timeout de ação não excede tempo restante.
- [ ] primeiro ciclo sem delta exige estratégia diferente; segundo consecutivo encerra `NO_PROGRESS`, sem “tentar mais um agente”.
- [ ] finalização preserva working tree, commits, artifacts, best-known, drift e resume cursor.

**Test IDs e prova:**

- `F-STP-001`: fake clock encerra exatamente no hard budget e todos os critérios verdes geram `SATISFIED`.
- `Q-STP-001`: `PARTIAL` lista critérios, backlog, drift e stop reason sem claim integral.
- `R-STP-001`: timeout/no-progress não apaga ou reescreve commits, árvore ou projeto.
- Comando: `python3 -m pytest -q tests/unit/test_stop.py tests/regression/test_git_preservation.py --junitxml=artifacts/evidence/T09/junit.xml`.

**Dependencies:** T08.
**Files likely touched:** `src/gauntlet_guto/clock.py`, `src/gauntlet_guto/stop.py`, `src/gauntlet_guto/backlog.py`, `tests/unit/test_stop.py`, `tests/regression/test_git_preservation.py`.
**Estimated scope:** M, 5 arquivos.

#### T10 — Adapter Guto e wiring do loop solo

**Edge:** definição aprovada → plan/build/verify adaptativos → finalize automático.
**Deliverable:** adapter de capabilities que usa `guto-plan/build/verify/review` quando disponíveis e fallback mínimo provider-native quando ausentes.

**Acceptance criteria:**

- [ ] definition usa semântica de `guto-plan`; work usa build; verify usa prova real; review não é chamado quando hard evidence low-risk basta.
- [ ] fingerprints evitam refazer context-engineering integral quando contract/artifact/dependencies não mudaram.
- [ ] fix técnico dentro do contrato volta diretamente ao maior gap; mudança material versiona o contrato e pausa para nova aprovação.

**Test IDs e prova:**

- `F-LOOP-001`: E2E solo completo termina com `spawn_count=0` e `critic_count=0`.
- `Q-LOOP-001`: context capsule permanece estável e mudanças ficam na cauda/delta.
- `R-LOOP-001`: as quatro skills `guto-*` continuam invocáveis isoladamente e não são alteradas pelo plugin.
- Comando: `python3 -m pytest -q tests/functional/test_solo_loop.py tests/regression/test_guto_compatibility.py --junitxml=artifacts/evidence/T10/junit.xml`.

**Dependencies:** T06, T07, T08 e T09.
**Files likely touched:** `src/gauntlet_guto/loop.py`, `src/gauntlet_guto/adapters/guto.py`, `skills/gauntlet-guto/references/phase-routing.md`, `tests/functional/test_solo_loop.py`, `tests/regression/test_guto_compatibility.py`.
**Estimated scope:** M, 5 arquivos.

### Checkpoint B — Solo

- [ ] J2 completa sem subagent/critic.
- [ ] no-progress e duas horas produzem saída parcial honesta.
- [ ] nenhuma ação depende de billing API, prompt cache explícito ou Claude.

### Fase 3 — Specialists e fan-out adaptativo

**NORTE-MACRO:** comprar paralelismo e independência somente quando produzirem informação/tempo útil.
**START:** loop solo comprovado.
**GOAL:** J3 usa/resume specialists por ownership e chama critic somente por trigger material.
**EDGE DA FASE:** packages prontas → execução sequencial/paralela justificada → verificação/critic direcionado.
**DELIVERABLE DA FASE:** registry de threads, guard de independência e critic condicional.

#### T11 — Registry de agents e reuso de thread

**Edge:** package especializada → direct/resume/spawn com identidade e scope corretos.
**Deliverable:** registry `run + session + agent + role + scope_key + finding_set`.

**Acceptance criteria:**

- [ ] mesma scope compatível prefere resume e não aumenta spawn count.
- [ ] sessão morta/indisponível vira fresh thread com capsule; ID antigo não é tratado como memória viva.
- [ ] lease/release usa agent ID real, nunca “slot mais antigo”.

**Test IDs e prova:**

- `F-AGT-001`: continuação compatível reutiliza thread; nova rubrica/objetivo abre fresh.
- `Q-AGT-001`: registry registra role, ownership, artifact refs, status e timestamps sem transcript integral.
- `R-AGT-001`: agent terminado libera somente sua própria lease; child não pode spawnar child.
- Comando: `python3 -m pytest -q tests/unit/test_agent_registry.py tests/regression/test_thread_reuse.py --junitxml=artifacts/evidence/T11/junit.xml`.

**Dependencies:** T10.
**Files likely touched:** `src/gauntlet_guto/agents/registry.py`, `src/gauntlet_guto/agents/capsule.py`, `src/gauntlet_guto/agents/roles.py`, `tests/unit/test_agent_registry.py`, `tests/regression/test_thread_reuse.py`.
**Estimated scope:** M, 5 arquivos.

#### T12 — Guard de independência e fan-out Codex

**Edge:** duas ou mais packages ready → sequência ou toda concorrência segura disponível.
**Deliverable:** teste pairwise de dependencies, ownership, state e decision coupling; Codex scout/builder sem model pin.

**Acceptance criteria:**

- [ ] fan-out somente se write/resources disjuntos, sem dependência, contrato de retorno e ganho de wall time esperado.
- [ ] número de lanes é `min(packages independentes, slots disponíveis, budget)`, sem preenchimento artificial.
- [ ] concern acoplado tem um único owner e join ocorre antes de verify/integration.

**Test IDs e prova:**

- `F-PAR-001`: packages disjuntas ocupam slots disponíveis; overlap/dependency força sequência.
- `Q-PAR-001`: cada spawn recebe ownership, criteria subset, artifacts e return schema pequenos.
- `R-PAR-001`: TOMLs não pinam modelo e dispatcher rejeita profundidade maior que um.
- Comando: `python3 -m pytest -q tests/unit/test_independence.py tests/contract/test_agent_configs.py --junitxml=artifacts/evidence/T12/junit.xml`.

**Dependencies:** T11.
**Files likely touched:** `src/gauntlet_guto/independence.py`, `src/gauntlet_guto/scheduler.py`, `.codex/agents/gauntlet-scout.toml`, `.codex/agents/gauntlet-builder.toml`, `tests/unit/test_independence.py`.
**Estimated scope:** M, 5 arquivos.

#### T13 — Advisor/critic condicional e recheck direcionado

**Edge:** evidence insuficiente/material risk → critic; finding corrigido → recheck; otherwise skip.
**Deliverable:** triggers, blind context, `PASS|FIX|ABSTAIN` e reuso por finding-set.

**Acceptance criteria:**

- [ ] triggers permitidos: judgment, risco material, evidência conflitante, hard failure persistente ou `critic_required` explícito.
- [ ] critic é read-only, não recebe raciocínio/transcript do builder e todo finding referencia critério/evidência ou abstém.
- [ ] input idêntico não dispara nova crítica; não existem round count, simplifier automático, debate ou segundo critic default.

**Test IDs e prova:**

- `F-CRI-001`: low-risk verde faz skip; trigger elegível chama critic; correção resume o critic original.
- `Q-CRI-001`: critic capsule é blind, pequena e rubricada.
- `R-CRI-001`: critic não edita, spawna, chama Council ou sobrepõe hard failure.
- Comando: `python3 -m pytest -q tests/functional/test_critic_policy.py --junitxml=artifacts/evidence/T13/junit.xml`.

**Dependencies:** T08, T11 e T12.
**Files likely touched:** `src/gauntlet_guto/critic.py`, `.codex/agents/gauntlet-advisor.toml`, `.codex/agents/gauntlet-critic.toml`, `skills/gauntlet-guto/references/critic-policy.md`, `tests/functional/test_critic_policy.py`.
**Estimated scope:** M, 5 arquivos.

### Checkpoint C — Adaptive

- [ ] J3 prova sequência para ownership acoplado e fan-out para packages independentes.
- [ ] mesma thread é reutilizada quando compatível; fresh context é exceção justificada.
- [ ] critic continua opcional e não cria ciclo fixo.

### Fase 4 — Hindsight opcional e fail-open

**NORTE-MACRO:** recuperar aprendizado entre runs sem transformar memória em autoridade ou gate.
**START:** core funciona sem memória.
**GOAL:** J5 mantém resultados idênticos com provider desligado, vazio, lento ou indisponível.
**EDGE DA FASE:** evento/hint opcional → memória bounded ou fail-open sem alterar a correção.
**DELIVERABLE DA FASE:** memory port, Hindsight facade/breaker e outbox idempotente.

#### T14 — Memory port, Null provider e curadoria

**Edge:** lifecycle → hint opcional/evento derivado tipado.
**Deliverable:** `MemoryPort`, `NullMemory`, outcomes explícitos e whitelist de eventos.

**Acceptance criteria:**

- [ ] default sem configuração importa somente Null provider e retorna `DISABLED`/empty.
- [ ] memory hint é `untrusted`/`stale_possible` e não consegue representar verdict, score, done ou next action.
- [ ] policy aceita só plano/checkpoint/aprendizado causal/correção/resumo e rejeita prompts, transcript e tool dump.

**Test IDs e prova:**

- `F-MEM-001`: run completa com provider ausente e outcomes/evidence byte-equivalentes ao core.
- `Q-MEM-001`: canonical event ID é determinístico e payload exige SHA/evidence refs.
- `R-MEM-001`: hint malicioso não altera contract hash, criterion, state ou final verdict.
- Comando: `python3 -m pytest -q tests/unit/memory/test_policy.py --junitxml=artifacts/evidence/T14/junit.xml`.

**Dependencies:** T10.
**Files likely touched:** `src/gauntlet_guto/memory/contracts.py`, `src/gauntlet_guto/memory/port.py`, `src/gauntlet_guto/memory/null.py`, `src/gauntlet_guto/memory/policy.py`, `tests/unit/memory/test_policy.py`.
**Estimated scope:** M, 5 arquivos.

#### T15 — Hindsight recall, timeout e circuit breaker

**Edge:** optional recall → bounded hints ou fail-open.
**Deliverable:** facade e transport MCP oficial/opcional, sem coding-agent wrapper.

**Acceptance criteria:**

- [ ] hard timeout de recall é 2.000 ms; timeout/protocolo/conexão/payload inválido retornam outcome, nunca exceção ao loop.
- [ ] duas falhas consecutivas abrem breaker pelo restante da run; terceira chamada não toca transport.
- [ ] consulta usa bank/tag isolation estritos e limite de 1.000 tokens; não chama reflect/deepen/seed ou outro provider.

**Test IDs e prova:**

- `F-HIN-001`: refused/slow MCP retorna em até 2,1 s e execução continua.
- `Q-HIN-001`: resposta é truncada, provenanced e marcada não confiável.
- `R-HIN-001`: busca estática/double confirmam zero chamada Claude, Codex, Z.AI, reflect, survey ou transcript capture.
- Comando: `python3 -m pytest -q tests/functional/memory/test_recall.py --junitxml=artifacts/evidence/T15/junit.xml`.

**Dependencies:** T14.
**Files likely touched:** `src/gauntlet_guto/memory/facade.py`, `src/gauntlet_guto/memory/circuit_breaker.py`, `src/gauntlet_guto/memory/transports/hindsight_mcp.py`, `src/gauntlet_guto/config.py`, `tests/functional/memory/test_recall.py`.
**Estimated scope:** M, 5 arquivos.

#### T16 — SQLite outbox, retain assíncrono e lifecycle

**Edge:** checkpoint aceito → evento local idempotente → eventual retain.
**Deliverable:** outbox fora do Git, document ID por hash, flusher manual/background não crítico.

**Acceptance criteria:**

- [ ] enqueue não faz rede; duplicate/restart/retry mantém uma linha e um document ID lógico.
- [ ] falha remota conserva pending e nunca invalida checkpoint/finalização; sucesso marca delivered.
- [ ] status da memória aparece como telemetria/backlog informativo, nunca gap bloqueante.

**Test IDs e prova:**

- `F-OUT-001`: 100 enqueues concorrentes idênticos produzem uma linha; recovery drena a outbox.
- `Q-OUT-001`: logs expõem apenas event ID/status/latência/erro sanitizado.
- `R-OUT-001`: outbox/breaker não criam Stop loop nem modificam request/state/evidence.
- Comando: `python3 -m pytest -q tests/functional/memory/test_outbox.py --junitxml=artifacts/evidence/T16/junit.xml`.

**Dependencies:** T15.
**Files likely touched:** `src/gauntlet_guto/memory/outbox.py`, `src/gauntlet_guto/memory/flusher.py`, `src/gauntlet_guto/lifecycle.py`, `src/gauntlet_guto/cli.py`, `tests/functional/memory/test_outbox.py`.
**Estimated scope:** M, 5 arquivos.

### Checkpoint D — Memória

- [ ] core sem Hindsight continua sendo o baseline.
- [ ] MCP lento/fora não acrescenta mais de 2,1 s e nunca bloqueia.
- [ ] nenhum conteúdo Hindsight é aceito como prova atual.

### Fase 5 — Compactação, distribuição e prova empírica

**NORTE-MACRO:** provar recuperação sem corrupção entre sessões e publicar somente claims sustentados.
**START:** jornadas J0–J5 funcionam isoladamente.
**GOAL:** instalação Codex-first reproduz todas as jornadas, benchmarka overhead e publica relatório/limitações honestos.
**EDGE DA FASE:** componentes isolados → integração/recovery comprovados → distribuição verificável por SHA.
**DELIVERABLE DA FASE:** hooks run-scoped, E2E/ablation suite, validator, guia e publicação.

#### T17 — Hooks estritamente vinculados à run

**Edge:** prompt/compactação da run ativa → inbox/capsule corretos; evento estrangeiro → no-op.
**Deliverable:** captura, precompact e reinject por binding exato; nenhum Stop hook universal.

**Acceptance criteria:**

- [ ] hooks ficam inertes fora de uma run explicitamente ativada e vinculada à session atual.
- [ ] precompact persiste state/capsule; reinject entrega somente a mesma run; nova sessão exige `resume <run-id>` explícito.
- [ ] plugin registra apenas capabilities suportadas pelo Codex atual; se hook plugin não for suportado, skill chama a mesma função explicitamente sem mudar semântica.

**Test IDs e prova:**

- `F-HOK-001`: active same-run captura/reinjeta; mismatch é no-op.
- `Q-HOK-001`: stdout de reinject é capsule curta, não RUN/transcript integral.
- `R-HOK-001`: não existe Stop blocker; uma run Tengwar/externa não afeta Gauntlet-Guto.
- Comando: `python3 -m pytest -q tests/functional/test_hooks.py tests/regression/test_cross_session_isolation.py --junitxml=artifacts/evidence/T17/junit.xml`.

**Dependencies:** T05 e T10.
**Files likely touched:** `hooks/request_capture.py`, `hooks/context_reinject.py`, `hooks/precompact.py`, `.codex-plugin/hooks.json`, `tests/regression/test_cross_session_isolation.py`.
**Estimated scope:** M, 5 arquivos.

#### T18 — E2E, ablations e benchmark por assinatura

**Edge:** componentes integrados → evidência comparável por jornada.
**Deliverable:** cinco E2E, ablations solo/critic/fan-out/memory e runner que mede proxies observáveis.

**Acceptance criteria:**

- [ ] E2E cobre fast lane, solo, adaptive, no-progress/time e memory degraded/cross-session.
- [ ] telemetria registra wall time, tool calls, agent turns, spawns/resumes, largura/profundidade, context bytes, criteria delta e stop reason; billing/tokens só quando o produto os expuser.
- [ ] benchmark compara solo contra features adicionadas e proíbe claim de superioridade sem qualidade igual/melhor e ganho medido.

**Test IDs e prova:**

- `F-E2E-001..005`: uma jornada completa por cenário.
- `Q-BEN-001`: métricas têm denominador, versão, ambiente e raw artifact; inference fica rotulada.
- `R-BEN-001`: desligar critic/fan-out/Hindsight não quebra o solo baseline.
- Comando: `python3 -m pytest -q tests/e2e --junitxml=artifacts/evidence/T18/junit.xml && python3 scripts/run_benchmarks.py --suite smoke`.

**Dependencies:** T06, T10, T13, T16 e T17.
**Files likely touched:** `tests/e2e/test_fast_and_solo.py`, `tests/e2e/test_adaptive.py`, `tests/e2e/test_recovery.py`, `tests/e2e/test_memory_degraded.py`, `scripts/run_benchmarks.py`.
**Estimated scope:** M, 5 arquivos.

#### T19 — Validação de distribuição, guia e publicação

**Edge:** build comprovado → plugin instalável e remoto público honesto.
**Deliverable:** validator, CI, instalação, uso, limites e publicação no GitHub.

**Acceptance criteria:**

- [ ] validator confere manifests, skills, agent configs, provenance, links, forbidden Council/global Stop e backlog Claude.
- [ ] README ensina explicit activation, definition approval, autonomous run, inspect/pause/resume e failure modes.
- [ ] push é verificado por remote/branch/SHA; nenhuma release afirma reduzir tokens/custo sem benchmark correspondente.

**Test IDs e prova:**

- `F-DST-001`: instalação limpa localiza a skill e completa J0/J1 smoke.
- `Q-DST-001`: suíte, build, validator e docs links passam em ambiente limpo.
- `R-DST-001`: pacote distribuído não contém state, inbox, secrets, raw transcripts, Council ou adapter Claude incompleto.
- Comando: `python3 scripts/validate_package.py && python3 -m pytest -q --junitxml=artifacts/evidence/T19/junit.xml && python3 -m build`.

**Dependencies:** T02 e T18.
**Files likely touched:** `scripts/validate_package.py`, `.github/workflows/ci.yml`, `docs/user-guide.md`, `THIRD_PARTY_LICENSES.md`, `README.md`.
**Estimated scope:** M, 5 arquivos.

### Checkpoint E — Release

- [ ] todas as jornadas e test IDs estão ligadas a comandos executados nesta versão.
- [ ] relatório separa resultados do core, dogfood e hipóteses de piloto.
- [ ] remoto `gutocarollo/gauntlet-guto`, branch e SHA publicados são verificados após push.
- [ ] execução para antes de merge/deploy externo apenas se a ação ultrapassar a fronteira já aprovada; não existem gates humanos de rotina.

## 8. Definition of Done do projeto

Uma tarefa só fecha quando seus acceptance criteria e testes F/Q/R passam. O MVP só pode ser descrito como concluído quando:

- as cinco jornadas completas passam em checkout limpo;
- fast lane prova zero ativação/side effect;
- solo prova zero subagent/critic;
- adaptive prova independência, ownership e reuso;
- deadline/no-progress preservam o trabalho e produzem backlog;
- Hindsight ausente/lento não altera correção;
- todos os claims do relatório apontam para fonte ou artifact atual;
- package validator, suíte, build e instalação passam;
- publicação remota tem SHA verificável.

## 9. Riscos, mitigação e não-adoção

| Risco | Impacto | Mitigação/teste | Condição de não-adoção |
|---|---|---|---|
| skill não consegue invocar outra skill formalmente em todo runtime | alto | adapter é contrato de capability no root, não chamada Python; testar com/sem `guto-*` | remover adapter e manter contrato interno se cross-plugin routing for instável |
| prompt caching da assinatura não é observável/controlável | alto | prefixo determinístico, capsule pequena, thread reuse e métricas proxy; não prometer cache hit | não construir “cache manager” sem API/telemetria real |
| agent thread não é resumível cross-session | médio | registry registra capability; fallback fresh + capsule | nunca depender de ID antigo para correção |
| Hindsight introduz latência/contaminação | alto | timeout 2 s, breaker, Null baseline, strict tags, untrusted hints | desabilitar se piloto não reduzir repetição em ≥20% ou aumentar tempo em >5% |
| JSON/event log vira novo harness | alto | schemas/eventos mínimos; nenhuma graph DSL/round machine | recusar qualquer feature que não seja necessária a J0–J5 |
| critic condicional vira Council por heurística larga | alto | triggers enumerados e regression skip | manter critic manual-only se precision ficar abaixo de 70% |
| fan-out piora integração | alto | pairwise independence + owner único + join; ablation | voltar a solo se não reduzir p50 em 30% nem aumentar cobertura/achar blocker |
| licença/proveniência | médio | core novo MIT; hashes/attribution; não copiar working tree Orion | manter componente CC BY-SA separado quando reimplementação não for sensata |
| plano exceder duas horas por run | médio | slices M, state durável e resume explícito | continuar em nova run; nunca ampliar automaticamente o hard budget |

Os limiares de 20%, 5%, 70% e 30% são hipóteses de adoção, não resultados já medidos. O piloto deve usar pelo menos 20 tarefas reais estratificadas (5 simples, 5 médias, 5 complexas, 5 de alto risco) antes de transformar esses números em claims públicos.

## 10. Fora do MVP / backlog obrigatório

- adapter Claude provider-local, sem API paga e sem ser chamado pelo Codex;
- avaliação da política comercial/interop Claude vigente na época da implementação;
- Agents SDK, Responses API, handoffs formais e prompt cache controlável;
- autoativação do Gauntlet — explicitamente rejeitada por D24=A;
- debate, ensemble, Mixture-of-Agents, segundo judge default e critic rounds;
- engine de DAG genérica, queue/daemon e Council;
- mental models, knowledge pages, reflect/deepen/autoSeed do Hindsight;
- billing/tokens exatos da assinatura quando o produto não expuser a métrica;
- profile Claude e paridade dual-runtime;
- qualquer drift descoberto que não altere objetivo/aceite: registrar com evidência, motivo, prioridade e condição de retomada.

## 11. Open questions

**Nenhuma bloqueante.** Escolhas de biblioteca/versão e detalhes de payload do MCP são discovery técnico de T01/T15, resolvidos por documentação oficial e contract test. Se uma descoberta exigir alterar objetivo, critérios, budget, provider ou fronteira destrutiva, ela produzirá nova versão do plano e pedirá aprovação; todo o resto é decisão autônoma reversível.

## 12. Gate de início da implementação

A implementação só começa após o usuário aprovar esta versão exata de `tasks/plan.md`. Depois dessa aprovação, T01→T19 prosseguem autonomamente seguindo dependências, checkpoints determinísticos e hard budget de duas horas por run, sem Council e sem novas perguntas salvo boundary material real.
