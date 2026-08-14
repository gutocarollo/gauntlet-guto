---
title: Weighted comparison of Gauntlet-Guto, Orion's Belt, and Guto Skills
status: active
updated: 2026-08-13
scope: docs/audit
---

# Comparativo multicritério ponderado

## Veredito

Para o objetivo declarado pelo dono — definição cuidadosa, uma aprovação de
plano e depois execução automática adaptativa sem Council obrigatório — o
**Gauntlet-Guto no estado auditado deste commit obtém 8,33/10**, seguido por **Orion's
Belt 6,95/10** e **Guto Skills 5,92/10**.

Isso não é um benchmark de qualidade absoluta. É uma função de valor explícita
para este caso de uso. As notas são ordinais, de 0 a 10, e o total apenas aplica
os pesos declarados; duas casas decimais são o resultado da aritmética, não uma
alegação de precisão experimental. Não há dados suficientes para atribuir
economia de tokens, duração ou consumo de subscription a qualquer opção.

## Escopo e snapshots

- **Orion's Belt:** `4b1ee8a8a6a6c7fb2e5916640bbae191349a3558`.
- **Guto Skills:** `6e8f0c7840cc0919e4ffb76bd250f039747e2b34`.
- **Gauntlet-Guto:** o estado versionado junto com este relatório, derivado da
  base `ef08f8678c50a8005525fc4774c3c3717ff1af58` e incluindo `pipeline.py`,
  `pause.py`, `knowledge.py` e esta auditoria. A publicação remota é uma prova
  separada e deve ser conferida pelo SHA do branch.

A matriz detalhada de mecanismos e decisões de migração está em
[Orion × Gauntlet migration matrix](orions-gauntlet-migration-matrix.md). Este
documento não reconta hooks por arquivo: reduz as capacidades a dez resultados
funcionais para evitar premiar duplicação física.

## Método

Escala comum:

| Nota | Interpretação |
|---:|---|
| 0–2 | ausente ou apenas intenção documental |
| 3–4 | existe parcialmente, mas depende de operação manual ou não fecha o ciclo |
| 5–6 | funcional com limitações materiais para o objetivo avaliado |
| 7–8 | forte e utilizável; existem gaps explícitos ou composição externa |
| 9 | muito forte, com contrato executável e evidência local |
| 10 | referência mais completa entre os três no snapshot, não “perfeito” |

Os pesos somam 100 e refletem a prioridade declarada: autonomia adaptativa e
baixo engessamento valem mais que quantidade de gates. “Eficiência” abaixo é
**eficiência arquitetural por proxies** — fast lane, ausência de etapas fixas,
reuso e critic condicional —, não consumo medido de tokens.

| ID | Critério | Peso | Por que pesa isso |
|---|---|---:|---|
| C1 | Fidelidade ao pedido e anti-drift | 12 | O loop longo não pode otimizar o objetivo errado. |
| C2 | Descoberta, MetaPrompt e plano | 13 | A autonomia só começa depois de uma definição e plano julgáveis. |
| C3 | Autonomia adaptativa pós-aprovação | 14 | É o resultado central pedido pelo dono. |
| C4 | Flexibilidade e eficiência arquitetural | 13 | Council/reviews universais causaram o incidente operacional relatado. |
| C5 | Verificação, evidência e review | 12 | Velocidade sem prova não fecha critérios. |
| C6 | Continuidade, recovery e pausa | 10 | Runs longas precisam sobreviver a sessão e interrupção. |
| C7 | Context engineering, memória e reuso | 9 | Contexto relevante deve ser preservado sem reencher todo agente. |
| C8 | Wiki, indexação e curadoria | 7 | Conhecimento navegável reduz redescoberta, mas não deve virar gate universal. |
| C9 | Portabilidade por subscription/provider | 5 | O uso real é Codex/Claude por assinatura, sem model API própria. |
| C10 | Segurança e governança proporcional | 5 | Proteções materiais importam; regras triviais não devem dominar o prompt. |

Fórmula: `total = soma(peso × nota) / 100`.

## Resultado ponderado

| Critério | Peso | Orion's Belt | Guto Skills | Gauntlet-Guto |
|---|---:|---:|---:|---:|
| C1 — fidelidade/anti-drift | 12 | 9 | 7 | 9 |
| C2 — descoberta/MetaPrompt/plano | 13 | 7 | 8 | 9 |
| C3 — autonomia adaptativa | 14 | 4 | 3 | 9 |
| C4 — flexibilidade/eficiência arquitetural | 13 | 3 | 6 | 9 |
| C5 — verificação/evidência/review | 12 | 9 | 8 | 8 |
| C6 — continuidade/recovery/pausa | 10 | 8 | 2 | 8 |
| C7 — contexto/memória/reuso | 9 | 7 | 8 | 8 |
| C8 — wiki/indexação/curadoria | 7 | 10 | 3 | 6 |
| C9 — portability/subscription | 5 | 7 | 9 | 7 |
| C10 — segurança/governança | 5 | 9 | 6 | 8 |
| **Total ponderado** | **100** | **6,95** | **5,92** | **8,33** |

## Justificativa auditável por critério

### C1 — Fidelidade ao pedido e anti-drift

- **Orion's Belt — 9:** possui captura/reinjeção do pedido, âncora original e
  confronto do review com o estimand; é uma das partes fortes preservadas.
  Evidência: `templates/.harness/hooks/request-ledger.py`,
  `templates/.harness/hooks/request-reinject.py` e a seção “Fidelity to the
  estimand” da matriz de migração.
- **Guto Skills — 7:** `guto-plan` manda preservar pedido original e emendas,
  mas a distribuição é um conjunto de skills; não fornece ledger durável ou
  binding por run. Evidência: `skills/guto-plan/SKILL.md:44-45,70-79`.
- **Gauntlet-Guto — 9:** mantém inbox/anchor e inclui goal, real bar, regras,
  fronteiras e emendas aceitas no MetaPrompt hash-bound. Evidência:
  `src/gauntlet_guto/request_ledger.py:128-296` e
  `src/gauntlet_guto/pipeline.py:243-340`.

### C2 — Descoberta, MetaPrompt e plano

- **Orion's Belt — 7:** tem protocolo de exploração, clarification gates e
  planejamento/revisão do Council, mas não modela a cadeia MetaPrompt → prompt
  → plano como artefatos separados e a topologia fixa cobra custo mesmo quando
  a decisão já está madura. Evidência: `docs/manual/17-protocolo-exploracao.md`
  e `docs/manual/11-council-subagents.md`.
- **Guto Skills — 8:** a composição é conceitualmente forte:
  `context-engineering` sempre primeiro, `interview-me`/`idea-refine` e
  `clarification-plan` condicionais, e `planning-and-task-breakdown` obrigatório.
  Falta um runtime que prove e encadeie os artefatos sem handoff humano.
  Evidência: `skills/guto-plan/SKILL.md:27-38,60-79,139-150`.
- **Gauntlet-Guto — 9:** Cycle 1 exige receipts de `context-engineering` e
  `idea-refine`, mais uma via de clarificação, e só fica READY sem decisão
  material aberta. Cycle 2 exige `clarification-plan`,
  `planning-and-task-breakdown` e exatamente um review final independente que
  passe. Evidência: `src/gauntlet_guto/pipeline.py:243-294,350-413`.

### C3 — Autonomia adaptativa pós-aprovação

- **Orion's Belt — 4:** executa autonomamente, mas o Council materializado
  atravessa dez estágios e os loops de quality/simplification/adversarial são
  parte da rota de risco médio/alto. A autonomia existe, porém a topologia é a
  fonte do engessamento. Evidência:
  `templates/.harness/lib/council_runtime.py:22-34` e
  `docs/manual/11-council-subagents.md`.
- **Guto Skills — 3:** Planning, Build, Verify e Review são explícitos e cada
  fase para para auditoria/invocação humana; isso dá controle, não ciclo
  automático. Evidência: `skills/guto-build/SKILL.md:131-154` e
  `skills/guto-verify/SKILL.md:119-139`.
- **Gauntlet-Guto — 9:** após o plano aprovado, a policy decide entre reparar
  alvos de finding bloqueante, verificar critérios restantes ou concluir; não
  há Council nem contador fixo de reviews. Evidência:
  `src/gauntlet_guto/pipeline.py:514-585` e
  `skills/gauntlet-guto/references/critic-policy.md:1-38`.

### C4 — Flexibilidade e eficiência arquitetural

- **Orion's Belt — 3:** sua cobertura é ampla, mas hooks, gates e estágios
  universais aumentam prompt, latência e superfície de falso positivo. O
  incidente de subscription é observacional; não existe telemetria que permita
  atribuir uma fração exata a cada mecanismo. Evidência detalhada e limites
  causais: [root-cause audit](orions-belt-root-cause.md).
- **Guto Skills — 6:** é mais leve e permite child skills condicionais, porém
  reexecuta `context-engineering` em cada fase e deixa os handoffs Build → Verify
  → Review ao humano. Evidência: `skills/guto-verify/SKILL.md:46-60` e
  `skills/guto-review/SKILL.md:46-61`.
- **Gauntlet-Guto — 9:** fast lane e solo path evitam spawn/critic; o critic só
  entra por trigger material, evidência determinística vem antes e input idêntico
  é deduplicado. Evidência: `README.md:32-51`,
  `src/gauntlet_guto/critic.py:187-227` e
  `tests/functional/test_solo_loop.py:51-85`. Isso reduz trabalho imposto por
  desenho, mas ainda não quantifica tokens ou tempo de modelo.

### C5 — Verificação, evidência e review

- **Orion's Belt — 9:** tem manifests, proof gate, release checks e review
  independente; perde um ponto porque cobertura ampla também pode bloquear por
  evidência periférica. Evidência: `engine/evidence/` e
  `engine/release_check.py:31-53`.
- **Guto Skills — 8:** `guto-verify` cria matriz claim→evidence, exige prova
  atual e reexecuta superfícies afetadas; `guto-review` classifica severidade.
  Evidência: `skills/guto-verify/SKILL.md:62-84,101-139` e
  `skills/guto-review/SKILL.md:75-130`.
- **Gauntlet-Guto — 8:** hard evidence precede opinião, apenas
  CRITICAL/BLOCKING/HIGH/REQUIRED reabre reparo e o restante vira backlog.
  Checkpoints/evidência completos ainda têm gaps de durabilidade descritos na
  matriz. Evidência: `src/gauntlet_guto/pipeline.py:48-68,514-585` e
  `src/gauntlet_guto/evidence.py:47-113`.

### C6 — Continuidade, recovery e pausa

- **Orion's Belt — 8:** Marathon, event log, ledgers e checkpoints são fortes,
  mas o singleton/global registry permitiu uma run alheia interferir nesta
  sessão. Evidência: `docs/manual/08-marathon-e-loops.md` e o finding de
  isolamento da matriz.
- **Guto Skills — 2:** tasks/plan, todo e state são convenções úteis, mas não há
  runtime de pause/resume, binding repo+run+session nem recuperação automática.
  Evidência: `skills/guto-plan/SKILL.md:144-150`.
- **Gauntlet-Guto — 8:** runs são isoladas e a pausa durável tem default exato de
  24 horas; expirar não retoma automaticamente e exige decisão explícita.
  Evidência: `src/gauntlet_guto/pause.py:20-28,68-123` e
  `tests/functional/test_pause_cli.py:10-25`.

### C7 — Context engineering, memória e reuso

- **Orion's Belt — 7:** reinjeção, reviewer reuse e knowledge providers dão
  continuidade, mas a carga ampla e o spawn frequente contribuíram para
  contextos grandes; Hindsight não é parte do Orion canônico. Evidência:
  `docs/manual/11-council-subagents.md` e a matriz de migração.
- **Guto Skills — 8:** tem a implementação de `context-engineering` mais madura
  entre as superfícies de skill: lexical + CodeGraph + reads focados, loop por
  novidade material e pack estreito. Não entrega memória durável entre runs.
  Evidência: `skills/context-engineering/SKILL.md:14-24,92-157,289-342`.
- **Gauntlet-Guto — 8:** compõe o context engineering do Guto, capsule/binding e
  reuso de thread compatível, além de Hindsight derivado opt-in/fail-open. Ainda
  não prova reattach cross-session em todo host. Evidência:
  `skills/gauntlet-guto/references/knowledge-routing.md:6-18`,
  `src/gauntlet_guto/capsule.py:22-166` e `src/gauntlet_guto/memory/`.

### C8 — Wiki, indexação e curadoria

- **Orion's Belt — 10:** é a referência do trio: schema temporal, índices por
  categoria, `docs/log.md`, lint de wiki, pending index e ref integrity, todos
  distribuíveis pelo harness. Evidência: `docs/manual/10-wiki-karpathy.md`,
  `engine/lint/docs_wiki_lint.py`, `engine/lint/pending_index.py` e
  `engine/lint/ref_integrity.py`.
- **Guto Skills — 3:** possui capacidade **no nível de skill** para ler docs
  canônicos via `context-engineering`, mas o snapshot não distribui
  `repo-wiki-curator`, constituição temporal, índices ou lint repo-wide. Isso é
  composição possível no ambiente, não feature do repositório Guto Skills.
  Evidência: `skills/context-engineering/SKILL.md:28-44` e inventário de
  `skills/` no SHA auditado.
- **Gauntlet-Guto — 6:** a organização não ficou totalmente de fora: o working
  tree criou `docs/SCHEMA.md`, `docs/index.md`, índices de categoria,
  `docs/log.md` e um detector read-only que roteia `repo-wiki-curator` quando o
  perfil é habilitado ou há sinais de wiki. Ele é deliberadamente opcional e
  limitado: não inclui o lint/pruner/renamer completo do Orion e não deve ser
  gate universal. Evidência: `docs/SCHEMA.md:8-44`,
  `skills/gauntlet-guto/references/knowledge-routing.md:1-42` e
  `src/gauntlet_guto/knowledge.py:81-150`.

### C9 — Portabilidade por subscription/provider

- **Orion's Belt — 7:** oferece superfícies Claude/Codex e instalador brownfield,
  porém leva bastante harness para cada consumidor. Evidência: `copier.yml` e
  `docs/manual/14-instalacao-e-update.md`.
- **Guto Skills — 9:** distribui plugins Claude e Codex, não precisa de runner de
  modelo por API e as fases são portáveis como instruções. Evidência:
  `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` e `README.md`.
- **Gauntlet-Guto — 7:** funciona Codex-first por subscription e não chama model
  API, mas adapter Claude por subscription continua backlog. Evidência:
  `README.md:8-16,182-189` e `docs/backlog.md`.

### C10 — Segurança e governança proporcional

- **Orion's Belt — 9:** tem maior cobertura determinística de prod, Git, deploy,
  segurança e integridade; o custo é globalidade/rigidez. Evidência: catálogo de
  gates da matriz e `engine/release_check.py:31-53`.
- **Guto Skills — 6:** boundaries e skills de hardening/review são úteis, mas a
  governança depende de o agente seguir a instrução; não há controller comum.
  Evidência: `skills/security-and-hardening/SKILL.md` e
  `skills/guto-review/SKILL.md:90-130`.
- **Gauntlet-Guto — 8:** aprovação é hash-bound, ação irreversível fora do
  contrato reabre decisão e a política preserva proteção destrutiva mínima sem
  Council. Enforcement final ainda depende do root/host. Evidência:
  `src/gauntlet_guto/contracts.py`, `src/gauntlet_guto/store.py` e
  `docs/architecture/runtime.md:30-40`.

## Sensibilidade e limites

O ranking não deve ser lido como universal:

1. Com os pesos-base, Gauntlet-Guto supera Orion por 1,38 ponto e Guto Skills por
   2,41 pontos porque autonomia adaptativa e ausência de loops fixos são a
   prioridade explícita.
2. Variar cada peso-base isoladamente em até ±20% e renormalizar não inverte o
   primeiro lugar: a vantagem do Gauntlet vem de vários critérios, não de uma
   única coluna. Isso é análise algébrica da matriz, não teste de produção.
3. Um perfil de organização regulada que concentre 45% em wiki/curadoria e
   segurança pode colocar Orion à frente. Isso confirma que Orion não é um
   projeto “ruim”; seu default é que não serve ao custo operacional desejado.
4. O comparativo não mede qualidade do modelo, tokens, cache hit, wall time ou
   quota da subscription. Esses resultados exigem replay/piloto estratificado
   nos mesmos pedidos e ambientes.
5. O Gauntlet-Guto foi avaliado pelo conteúdo deste commit. Se uma instalação
   usar revisão anterior sem `pipeline.py`, `pause.py` e `knowledge.py`, as
   notas C2, C3, C6 e C8 devem ser reduzidas.

## Gaps que permanecem relevantes

### Gauntlet-Guto

- verificar sempre o SHA remoto antes de tratar uma entrega como publicada;
- provar o ciclo completo em uso real pelo Codex, pois os contratos Python não
  chamam modelos nem garantem que o root executou uma skill só por receber um
  receipt;
- tornar backlog/checkpoints/evidence duráveis onde a matriz ainda marca
  parcial;
- piloto para tokens/latência/quota, sem transformar proxy em resultado;
- adapter Claude por subscription e prova de reattach cross-session;
- se a wiki virar requisito de um consumidor, portar lint/ref-integrity como
  **profile opt-in**, não restaurar um gate universal.

### Orion's Belt

- retirar Council e revisões sequenciais do default;
- manter wiki, request anchor, evidência, Marathon e integridade como profiles;
- substituir o grafo fixo por critic condicional e reparo orientado a severidade;
- isolar continuidade por repo+run+session para impedir sequestro entre tarefas.

### Guto Skills

- adicionar controller durável se quiser execução automática; hoje as fases
  encerram com handoff humano;
- fornecer integração explícita de memória/recovery/pause;
- decidir se wiki/curadoria pertence ao pacote ou permanece composição externa;
- evitar repetir exploração completa quando um capsule atual e compatível puder
  ser validado incrementalmente.

## Decisão arquitetural resultante

O caminho superior não é substituir Orion pelo Gauntlet-Guto inteiro nem
transformar Guto Skills em outro harness. É:

1. manter Guto Skills como biblioteca de competências especializadas;
2. usar o Gauntlet-Guto como policy adaptativa e estado de run;
3. portar do Orion, em profiles opcionais, wiki/indexação, evidência, Marathon e
   proteções materiais;
4. não portar Council obrigatório, sequência fixa de três revisões nem Stop
   gates globais.

Assim, a wiki deixou de estar ausente, mas também não voltou a dominar toda
tarefa: ela é descoberta e roteada quando o repositório a anuncia ou quando o
dono a habilita.
