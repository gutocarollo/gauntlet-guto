# Matriz comparativa Orion's Belt × Gauntlet Loop × Gauntlet-Guto

Data da auditoria: 2026-08-13.

Snapshots:

- Orion's Belt: commit canônico `4b1ee8a8a6a6c7fb2e5916640bbae191349a3558`;
- Gauntlet-Guto: base `ef08f8678c50a8005525fc4774c3c3717ff1af58` e conteúdo consolidado no commit que contém este relatório;
- Gauntlet Loop: artigo original de Matt Shumer, guia de loop engineering do Prompt Index e implementações públicas citadas em [Fontes](#fontes-e-limites-de-prova).

Este relatório responde quatro perguntas separadas para cada mecanismo: **o que existe**, **o que foi preservado**, **como foi adaptado** e **por que ficou de fora**. “Migrado” significa comportamento reimplementado em clean-room; não significa arquivo copiado. [`PROVENANCE.json`](../../PROVENANCE.json) registra `copied_files: []` para Orion's Belt.

## Veredito executivo

O Gauntlet-Guto não é uma atualização integral do Orion's Belt. É uma extração deliberadamente menor do seu núcleo útil, reorganizada pelo padrão Gauntlet:

1. **Foi preservado:** pedido original verbatim, aprovação humana única vinculada ao hash, estado/capsule duráveis por run antes da compactação, reinjeção exata, evidência ligada à revisão do artefato enquanto o controller vive, best-known in-process, isolamento de sessão/repositório, proteção de commits existentes e retomada explícita.
2. **Foi adaptado:** Council fixo virou scheduler direct-first; o throttle global foi separado em seleção por independência (implementada) e cap/ledger compartilhado (não migrado); verificação universal virou escada de evidência; adversarial review universal virou critic condicional; Marathon global virou runs isoladas; lessons globais deram lugar a capsule estreita e memória derivada opt-in.
3. **Foi rejeitado como default:** Council obrigatório, dez estágios sequenciais, quality + simplification + adversarial obrigatórios, Stop hooks globais, fan-out por disponibilidade, critic em toda tarefa e qualquer chamada própria de modelo por API. Hindsight é uma adição nova, não mecanismo do Orion canônico.
4. **Não foi portado por não pertencer ao core:** wiki Karpathy, design-system gates, UI evidence, deploy Swarm, Understand Anything, corpus Firecrawl, pacote Trail of Bits, Hookify, doctors de stack, hooks Git e o instalador Copier brownfield. São capabilities de projeto ou distribuição, não elementos necessários para um loop adaptativo.
5. **Permanece backlog:** adapter Claude por subscription, profiles instaláveis de gates, UI/clarification parity, workbench ao vivo, replay controlado Orion × Guto × Gauntlet, telemetria da quota da subscription e reattach de threads entre sessões.

O budget de 7.200 segundos continua sendo aceito como limite de admissão dentro do controller, mas a persistência de uma âncora monotônica entre processos **não é critério de release** por decisão expressa do dono em 2026-08-13. Ela aparece como limitação não bloqueante, não como justificativa para ampliar o harness.

## Como ler os status

| Status | Significado operacional |
|---|---|
| **MIGRADO-C** | Invariante comportamental preservado por implementação clean-room. |
| **ADAPTADO** | Conceito preservado, mas com trigger, autoridade ou topologia diferente. |
| **NOVO** | Glue/core original do Gauntlet-Guto sem equivalente direto no Orion. |
| **PARCIAL** | Parte observável existe; a equivalência completa não foi provada. |
| **NÃO MIGRADO — REJEITADO** | Ausência deliberada porque reproduziria rigidez, custo ou globalidade indesejada. |
| **NÃO MIGRADO — BACKLOG** | Capability desejável, mas ainda sem prova ou adapter executável. |
| **NÃO APLICÁVEL / COMPÕE** | Feature de domínio, instalação ou outro runtime que pode coexistir externamente sem entrar no core. |

Não existe um “percentual migrado” honesto: um único comportamento aparece em hook, skill, lib e gate de release ao mesmo tempo. Somar essas superfícies trataria duplicação física como valor funcional.

## Universo contado e drifts encontrados

| Superfície do Orion no SHA auditado | Realidade do código | Claim documental antigo | Observação |
|---|---:|---:|---|
| Hooks registrados distintos | **24** = 17 default + 7 condicionais | README: 23 = 16 + 7 | `engine/lint/readme_freshness.py` falha contra o próprio README. |
| Scripts físicos em `templates/.harness/hooks` | **26** | não aplicável | 24 registrados + `marathon-locate.sh` e `provision-push.sh` auxiliares. |
| Templates Hookify | **14 no máximo** | manual: “12 regras” e “cinco sempre” | O diretório contém 14 fontes; duas de context graph ficaram fora da tabela e, no default real, só três regras genéricas são renderizadas porque as UI rules são condicionais. |
| Git hooks | **2** | 2 | `pre-commit` e `pre-push`. |
| Release gates locais | **21** | 21 | Definidos em `engine/release_check.py:31-53`. |
| Estágios do Council materializado | **10** | 10 | `ANCHOR` até `DELIVERY` em `council_runtime.py:22-34`. |
| Nós do Control Graph dogfood | **11** | 11 | Inclui 3 terminais; é uma representação diferente do Council materializado. |
| Custom agents do Council | **4** | 4 | context-scout, implementer, adversarial-reviewer, test-auditor. |
| Arquivos-fonte top-level em `.harness/lib` | **32 no máximo** = 25 default + 7 condicionais | não há claim único | Understand (1), DS (4) e UI classname (2) são condicionais. |
| Suites autorais em `templates/tests` | **26** | não há claim único | Provas de regressão, não features novas; 25 constam no `_exclude` Copier e OI10 é o único drift. |
| Skills Claude templates | **43 no máximo** | não há claim único | Core, condicionais e pacote especializado/terceiro; não são 43 defaults. |
| Skills Codex templates | **21 no máximo** = 16 default + 5 condicionais | não há claim único | 19 diretórios em `.agents/skills` mais `run-*` e `deploy-*` na raiz compartilhada; a renderização real depende das respostas Copier. |
| Chaves de questionário Copier | **87** | não há claim único | Identidade, runtimes, stack, gates, docs e paths. |

Localizadores: `orions-belt@4b1ee8a:README.md:78-150`, `engine/lint/readme_freshness.py:31-114`, `docs/manual/07-hookify.md:45-64`, `engine/release_check.py:31-53`, `templates/.harness/lib/council_runtime.py:22-34` e `copier.yml:191-1000`.

## Matriz-mestra de capacidades

| Capacidade | Orion's Belt | Origem Shumer `[S]` / Prompt Index `[PI]` | Gauntlet-Guto | Decisão e motivo |
|---|---|---|---|---|
| Ativação | Harness ambiente em todo repo; Council podia ficar ativo por lifecycle | `[S]` prompt inicia; `[PI]` boundary/suitability | Skill explicit-only + classificador hookado no-op | **ADAPTADO:** [`openai.yaml`](../../skills/gauntlet-guto/agents/openai.yaml) desliga invocação implícita; o Codex ainda inicia um `UserPromptSubmit` local porque esse evento ignora matcher. J0 significa zero ativação/estado/output/model/network/spawn, não zero processo (B28). |
| Definição | Anchor + planos + contratos do Council | `[S]` goal + real bar; `[PI]` Objective + Metric + Boundary | `RunContract` hash-bound | **ADAPTADO:** uma aprovação material antes da autonomia, sem aprovar cada fase. |
| Pedido original | request-ledger + request-reinject + CURRENT-TASK | `[S]` confrontar artifact com goal/bar; `[PI]` durable state | inbox + anchor imutável + capsule | **MIGRADO-C:** evita drift sem reinjetar transcript integral. |
| Orquestração | Grafo/estágios fixos e gates em cada mutação/Stop | `[S]` lead decompõe e critic aponta maior gap; `[PI]` engineered loop | scheduler direct-first | **NÃO MIGRADO — REJEITADO** o grafo universal; **PARCIAL** o largest-gap-first, pois o código escolhe hard/cheap sem ranking de impacto (B20). |
| Execução simples | Podia herdar Council inteiro | `[PI]` declare quando não usar loop | root direto, zero subagents/critics | **NOVO/ADAPTADO:** J0/J2 provam fast lane e solo path. |
| Decomposição | Fase → item → slice obrigatórios | `[S]` menores partes julgáveis separadamente | `WorkPackage` por critério/ownership | **ADAPTADO:** pacote existe somente quando traz prova ou paralelismo útil. |
| Paralelismo | Cap de slots; Council/subagents disponíveis | `[S]` lead decide separação; `[PI]` só trabalho independente | claim de deps/writes/resources/state/decisions | **ADAPTADO/PARCIAL:** slot livre não é motivo; claims continuam caller-supplied. |
| Builder | Implementer do Council | `[S]` builder por parte importante | root ou `gauntlet-builder` com ownership | **ADAPTADO:** builder é capability, não estágio obrigatório. |
| Critic | Quality e adversarial independentes, com reentrada | `[S]` critic fresco compara artifact real à barra | critic blind e condicional | **PARCIAL/ADAPTADO:** independência de informação parcial; critic não roda em prova determinística simples e pode ser retomado. |
| Simplificação | Estágio obrigatório entre quality e adversarial | `[S]` não é elemento core | ausente do core | **NÃO MIGRADO — REJEITADO:** pode ser skill externa quando um gap real justificar. |
| Verificação | Validation + quality + adversarial + proof/delivery | `[S]` real bar/artifact; `[PI]` Metric/receipts | ladder V0–V4, hard failure domina | **ADAPTADO:** prova barata primeiro; opinião nunca compensa teste vermelho. |
| Evidência de conclusão | proof_evidence + completion Stop gate | `[S]` inspect actual artifact; `[PI]` observable receipts | EvidenceManifest/checkpoint revision-scoped em memória | **PARCIAL/ADAPTADO:** sem Stop global; a lógica de freshness existe, mas manifests/checkpoints não são serializados. |
| Estado durável | Marathon, Council ledger, event log e checkpoints | `[PI]` estado fora da conversa | contract/state/events/inbox/capsule por run | **PARCIAL/ADAPTADO:** multi-run sem singleton `ACTIVE`, porém packages, attempts, evidence e checkpoints ainda não são duráveis. |
| Compactação | precompact/reinject globais | `[PI]` conter context rot/failed approaches | capsule ≤ ~3.000 tokens com hash/refs | **PARCIAL/ADAPTADO:** cauda pequena, mas não preserva failed approaches/controller completo. |
| Thread reuse | Reviewer mantido nas rodadas do Council | `[S]` critic fresco; caching/reuse é assunto de runtime | reuse por campos de compatibilidade | **DIVERGE/PARCIAL:** economiza contexto, mas não satisfaz sempre fresh critic; B08. |
| No-progress | Marathon tinha contador de blocos | `[S]` diminishing returns/compute; `[PI]` estratégia nova | policy de zero-delta | **PARCIAL:** helper existe, integração automática não. |
| Live progress | RUN.md/estado; loop de manutenção | `[S]` workbench/HTML recomendado | status/list e artefatos, sem UI ao vivo | **NÃO MIGRADO — BACKLOG B14.** |
| Memória | lessons global; Hindsight não faz parte do Orion canônico | `[PI]` durable state, sem tecnologia prescrita | Hindsight derivado, opt-in e fail-open | **NOVO/ADAPTADO:** não confundir memória externa com autoridade. |
| Conhecimento de código | provider contract/Understand/Knowledge Graph | `[S]/[PI]` ferramentas observam o resultado | ferramentas nativas do host; sem graph embutido | **NÃO APLICÁVEL / COMPÕE:** CodeGraph/LSP podem ser usados pelo root. |
| Segurança de ações | Gates de prod, Hookify, Git hooks, installer fail-closed | `[PI]` gate deploy/delete/spend/secrets/communication | boundaries + proteção destrutiva mínima | **PARCIAL/ADAPTADO:** política/enforcement real continua no projeto/host. |
| Distribuição | Copier brownfield para Claude/Codex/Antigravity | Não definido por `[S]` nem `[PI]` | plugin Codex + wheel Python separados | **NOVO:** evita injetar dezenas de arquivos no projeto-alvo. |
| Providers/modelos | Dual runtime e modelo configurável do reviewer | `[S]` recomenda agentic harness/modelo forte; não interop | Codex subscription; zero model API | **PARCIAL:** Claude subscription é B01; Sonnet/Haiku não são chamados pelo Codex. |
| Observabilidade/custo | JSONL/traces/evals, mas incidente sem breakdown causal | `[S]` compute stop; `[PI]` budget/receipts | benchmark proxy, events; sem quota real | **PARCIAL/BACKLOG B02/B07/B09:** nenhum claim de economia autorizado. |

## Tudo que pertence ao Gauntlet Loop

Esta seção separa o método de Matt Shumer da disciplina mais ampla de loop engineering. GL01–GL14 formam o mecanismo central; GL15 é uma recomendação operacional para runs longas e GL16 é uma passagem opcional de smoothing. LE01–LE12 são salvaguardas do guia do Prompt Index, não requisitos históricos do prompt de Claude of Duty.

### Núcleo canônico de Matt Shumer

| ID | Elemento | Fonte | Estado no Gauntlet-Guto | Por quê |
|---|---|---|---|---|
| GL01 | Usar um agentic harness que abre arquivos, roda ferramentas e observa resultados | “First, use an actual agent” | **MIGRADO-C** | O root do Codex é o executor; Python não finge ser model runner. |
| GL02 | Dar o objetivo/destino, não prescrever toda implementação | “Give it the goal, not your implementation” | **MIGRADO-C** | `objective` representa o goal/destination de Shumer e o Objective posterior do Prompt Index; o nome/schema não pertence ao cânon original. |
| GL03 | Fornecer uma barra concreta e inspecionável | “Give it a real bar” | **MIGRADO-C** | critérios e `ProofContract` ligam sucesso a procedimento/artefato. |
| GL04 | Lead agent escolhe a decomposição | “Let the agent split the work” | **ADAPTADO** | O root cria `WorkPackage`; nenhum DAG universal é imposto. |
| GL05 | Dividir só em partes melhoráveis e julgáveis separadamente | “Let the agent split the work” | **MIGRADO-C** | `acceptance_ids`, ownership e independence claims tornam a separação declarativa/falsificável pelo policy. |
| GL06 | Builder por parte importante | “The whole idea” | **ADAPTADO** | Builder pode ser root ou specialist; não nasce um agente por item automaticamente. |
| GL07 | Builder não avalia o próprio trabalho | “Never let the builder grade itself” | **ADAPTADO** | Provas determinísticas podem bastar; quando há julgamento, critic é separado/read-only. |
| GL08 | Critic recebe contexto fresco sem justificativa do builder | “Never let the builder grade itself” | **PARCIAL/ADAPTADO** | Capsule omite a justificativa do builder, mas o registry pode retomar a mesma thread de critic; blind input não garante fresh conversation. |
| GL09 | Critic inspeciona o artefato real, não resumo | “Never let the builder grade itself” | **PARCIAL/ADAPTADO** | Refs e `input_revision` são obrigatórios, mas Python não dereferencia/prova conteúdo; inspeção real é obrigação do root/critic. |
| GL10 | Comparação direta/blind A/B quando possível | “Never let the builder grade itself” | **PARCIAL** | O critic fica cego à justificativa do builder, mas não existe randomização/anônimização A/B nem executor side-by-side. |
| GL11 | Identificar o maior gap significativo | “Never let the builder grade itself” | **PARCIAL** | O scheduler prioriza `hard_gap` e depois menor tempo estimado; não há severidade/impacto tipados nem ranking executável. |
| GL12 | Builder corrige esse gap e repete | “The whole idea” + “Never let the builder grade itself” | **ADAPTADO** | Uma mutação coerente por tentativa; repetição depende do root/policy, não de engine standalone. |
| GL13 | Não impor número arbitrário de rodadas | “Let it keep going” | **MIGRADO-C** | Não existem “3 reviews” fixos; stops são por estado/boundary, embora controller seja parcial. |
| GL14 | Parar por barra atingida, diminishing returns ou compute aceito | “Let it keep going” | **ADAPTADO** | Há all-pass, tempo, policy de no-progress e decisão humana; não há medição de compute/token/custo nem detector automático completo de diminishing returns. |
| GL15 | Workbench/HTML vivo para observar sem interromper | “Watch it without interrupting it” | **NÃO MIGRADO — BACKLOG B14** | Status existe, mas ainda não há view progressiva/HTML. |
| GL16 | Smoothing/integration pass opcional após waves | “An optional smoothing pass” | **NÃO MIGRADO — OPCIONAL/BACKLOG B22** | Shumer o chama de útil, mas não core. Integração é responsabilidade textual do root; não há executor. |

Fonte primária: [Matt Shumer, “How to Run a Gauntlet Loop”](https://somethingbig.ai/gauntlet-loop).

### Salvaguardas de loop engineering do Prompt Index

O Prompt Index separa explicitamente o **Gauntlet prompt-led** de Shumer da
disciplina de **loop engineering** para processos recorrentes. Gauntlet-Guto é
uma policy engineered inspirada pelo primeiro; os itens abaixo são da síntese
posterior, não retroativamente parte do cânon original.

| ID | Elemento | Estado no Gauntlet-Guto | Evidência/decisão |
|---|---|---|---|
| LE01 | Objective | **MIGRADO-C** | [`contracts.py`](../../src/gauntlet_guto/contracts.py) e hash de aprovação. |
| LE02 | Metric/verifier | **MIGRADO-C** | Proof contracts, evidence records e critic rubric. |
| LE03 | Boundary de ações, sucesso, segurança e escalada | **PARCIAL/ADAPTADO** | `Boundaries` registra strings in/out/constraints e mudança material exige hash novo; enforcement da ação irreversível fica no root/projeto. |
| LE04 | Ferramentas capazes de observar resultado real | **MIGRADO-C** | Codex root usa ferramentas nativas; policy recebe artifacts/evidence. |
| LE05 | Estado durável fora da conversa | **PARCIAL/ADAPTADO** | `.gauntlet/runs`, inbox, events e capsule são duráveis; packages/attempts/evidence/checkpoints não. |
| LE06 | Recovery de erro/compactação | **PARCIAL/ADAPTADO** | PreCompact + SessionStart recuperam contract/state/capsule por binding, mas não todo o estado do controller. |
| LE07 | Permissões e ações consequenciais atrás de gate humano | **PARCIAL/ADAPTADO** | O envelope aprovado instrui o root; o core não intercepta ferramentas/ações irreversíveis como sandbox. |
| LE08 | Maior critério não atendido + uma mudança coerente | **PARCIAL** | Packages/progress limitam a mudança, mas o scheduler escolhe hard/cheap, não o maior impacto mensurado. |
| LE09 | Registrar mudança, evidência, falha, next action e limites | **PARCIAL** | Capsule/events cobrem o núcleo; nem todos os eventos planejados são emitidos automaticamente. |
| LE10 | Estratégia diferente após repetição da mesma falha | **PARCIAL** | `NoProgressTracker` retorna `ALTERNATIVE_REQUIRED`, mas SoloLoop/controller não o integra automaticamente; a skill instrui o root. |
| LE11 | Workspace isolado para writes paralelos | **PARCIAL** | Ownership e independence existem; criação automática de worktree não. |
| LE12 | Gate humano final/review da run | **ADAPTADO** | O produto não força segundo gate para trabalho local; publicação/deploy seguem boundary do projeto. |
| LE13 | Separar condições de sucesso e falha | **PARCIAL** | `ProofContract` tipa `success_condition`; não há failure predicate na Definition Card. |
| LE14 | Proteger contra métrica gameable com múltiplos guardrails | **PARCIAL** | Múltiplos critérios são possíveis, mas não existe contrato de calibração/anti-gaming. |
| LE15 | Conter context rot e podar história stale | **PARCIAL** | Capsule é bounded; failed approaches e estado completo do controller não persistem. |
| LE16 | Paralelizar somente trabalho independente e manter owner coerente no acoplado | **ADAPTADO/PARCIAL** | Independence claims existem; não há workspace isolado automático e o host aplica ownership. |
| LE17 | Exigir receipts observáveis, não self-report | **PARCIAL** | Refs/revisão são obrigatórias, mas continuam strings opacas verificadas pelo host. |
| LE18 | Declarar quando não usar loop | **ADAPTADO** | Ativação explícita/J0 preservam fast lane; não existe suitability preflight executável. |
| LE19 | Integration pass e revisão humana final | **NÃO MIGRADO/ADAPTADO** | Integrator é B22; trabalho local pode finalizar sem segundo gate humano. |

Fonte: [Prompt Index, “AI Loop Engineering in 2026”](https://www.thepromptindex.com/ai-loop-engineering-gauntlet-loop-guide.html#three-elements), especialmente “Objective, Metric, Boundary”, “How to Run” e “Where AI Loops Fail”.

### O que o Gauntlet-Guto recusou do prompt original

| Linguagem/padrão original | Decisão | Motivo concreto |
|---|---|---|
| “fan out sub-agents” para cada item | **REJEITADO como default** | Claude of Duty mediu +0,46 e defeitos 60→47→66 em três waves paralelas; owner sequencial fez +1,00 e 66→26. |
| “separate harsh critic” para cada item | **ADAPTADO** | Critic só acrescenta informação em julgamento subjetivo, risco, conflito ou falha persistente. |
| “/loop until utterly perfect” | **REJEITADO literalmente** | “Perfeito” não é stop condition; o próprio Shumer admite parar por diminishing returns/compute. |
| “ultracode”/modelo específico | **NÃO APLICÁVEL** | O projeto usa modelos disponíveis na subscription Codex, sem pin ou API. |
| Barra inalcançável como sucesso literal | **REJEITADO** | Claude of Duty terminou em 5,05/10 e todos os critics preferiram Call of Duty; a referência foi direção, não prova de paridade. |

No único projeto visual Claude-of-Duty, medida causal venceu a opinião do critic:
capturas não isoladas variavam em 10/11 shots e uma baseline isolada tornou o
pixel diff reproduzível. Usar isso para colocar verificadores determinísticos
antes do LLM judge é uma **inferência de design** do Gauntlet-Guto, não benchmark
universal de coding, modelos ou hardware.

### Implementações adjacentes pesquisadas — não confundir com o cânon

| Referência | O que ela realmente é | O que foi aproveitado | O que não foi adotado |
|---|---|---|---|
| [`cgraves09/gauntlet`](https://github.com/cgraves09/gauntlet) | Projeto independente de mesmo nome: hill-climber de workspace contra task suite fixa; nenhuma atribuição a Shumer foi encontrada no snapshot | deterministic-first, uma mutação coerente e rejeição de regressão como padrões de design | README documenta judge/history/overfitting, mas no SHA auditado `run-suite.sh` usa `SCORE=CHECK_SCORE` e `latest.json`; judge, `history.tsv`, `score-task.sh` e teste explícito de overfitting não são executáveis nem foram portados. |
| [`jjuraszek/pi-gauntlet`](https://github.com/jjuraszek/pi-gauntlet) | Pipeline próprio do Pi com linhagem declarada Superpowers, não implementação de Shumer | fast lane, conformance do prompt, waves por files disjuntos e autonomia entre gates como ideias | Closure gate prova dispatch/exit code, não interpreta verdict; skip com motivo existe; cadence e verify-before-ship são advisories em memória. 13 skills, 7 personas e phase gates não foram copiados. |
| [`mshumer/Claude-of-Duty`](https://github.com/mshumer/Claude-of-Duty) | Artefato/case study que originou o nome e mediu limitações reais | barra externa, real artifact, baseline reproduzível, p50/p95/p99 e ownership coerente | Não prova AAA, eficiência econômica nem superioridade universal de multi-agent. |

O Gauntlet-Guto incorpora padrões, não dependências desses projetos. A implementação `cgraves09/gauntlet` exige API Anthropic e OpenClaw, incompatível com a decisão de usar subscription Codex. `pi-gauntlet` é uma evidência útil de fast lane, mas sua pipeline fixa é mais próxima do Council que do scheduler adaptativo desejado.

## Orion's Belt — todos os hooks e auxiliares

Fontes de registro: `orions-belt@4b1ee8a:templates/{claude}/settings.json.jinja:3-280` e `templates/{codex}/hooks.json.jinja:53-287`. A tabela usa a união de scripts registrados, não a contagem desatualizada do README.

| ID | Script | Evento/trigger Orion | Função | Estado no Gauntlet-Guto | Por que foi ou não foi migrado |
|---|---|---|---|---|---|
| OH01 | `dev-doctor.sh` | SessionStart, default | Snapshot/reap da stack dev | **NÃO APLICÁVEL / COMPÕE** | Stack/portas pertencem ao projeto-alvo; um doctor global voltaria a poluir toda sessão. |
| OH02 | `marathon-reinject.sh` | SessionStart resume/compact, default | Reinjeta run longa | **MIGRADO-C/ADAPTADO** | [`hook_runtime.py`](../../src/gauntlet_guto/hook_runtime.py) reinjeta somente binding repo+run+session, não o `ACTIVE` global. |
| OH03 | `git-doctor.sh` | SessionStart, default | Diagnostica checkout/hooks Git | **NÃO APLICÁVEL / COMPÕE** | Útil on-demand, mas não pertence ao hot path de toda run. |
| OH04 | `lessons-inject.sh` | SessionStart, default | Injeta lessons globais | **NÃO MIGRADO — REJEITADO como hook global** | Texto acumulado em toda sessão era custo/contexto alheio; memória derivada e capsule são estreitas. Promoção de lessons não foi portada. |
| OH05 | `harness-freshness.sh` | SessionStart, default | Detecta template instalado stale | **NÃO APLICÁVEL** | Plugin/wheel substituem Copier; versão é responsabilidade do package manager. |
| OH06 | `harness-block-guard.py` | SessionStart, default | Avisa edição dentro de bloco gerado | **NÃO APLICÁVEL** | Gauntlet-Guto não injeta marked blocks em AGENTS/CLAUDE; validator protege seu próprio pacote. |
| OH07 | `request-reinject.py` | SessionStart, default | Reancora pedido original | **MIGRADO-C/ADAPTADO** | Anchor imutável + capsule curta substituem reinjeção global/integral. |
| OH08 | `lei-zero-kickoff.py` | UserPromptSubmit, default | Injeta regra de buscar reuso | **NÃO APLICÁVEL / COMPÕE** | O root usa skills/contexto do host; forçar pesquisa em todo prompt conflita com fast lane. |
| OH09 | `request-ledger.py` | UserPromptSubmit, default | Captura prompt verbatim/emendas | **MIGRADO-C/ADAPTADO** | [`request_ledger.py`](../../src/gauntlet_guto/request_ledger.py) preserva inbox, receipt hashado e janela explícita; `start` fecha definition e PARTIAL/STOPPED exigem resume literal. |
| OH10 | `exploration-kickoff.py` | UserPromptSubmit, condicional | Injeta protocolo de exploração | **PARCIAL** | A definição exige exploração, mas não há gate/hook próprio. Um profile futuro depende de B11. |
| OH11 | `understand-context-inject.py` | UserPromptSubmit, condicional | Injeta regra de diff relativo do Understand | **NÃO APLICÁVEL / COMPÕE** | Integração específica do Understand; CodeGraph/LSP podem ser ferramentas externas do scout. |
| OH12 | `council-gate.py` | PreToolUse, PostToolUse e Stop, default | Enforce máquina do Council | **NÃO MIGRADO — REJEITADO** | Era o principal amplificador de topologia fixa; scheduler/checkpoint substituem somente os invariantes úteis. |
| OH13 | `understand-apps-diff-guard.sh` | PreToolUse Bash, condicional | Valida diff relativo para graph refresh | **NÃO APLICÁVEL / COMPÕE** | Guard específico do provider/repo, não do loop. |
| OH14 | `subagent-throttle.sh` | PreToolUse spawn, default | Reserva cap/slot | **PARCIAL** | Independence decide se spawn agrega valor, mas `available_slots` vem do host e o AgentRegistry não impõe um cap global/process-safe equivalente. |
| OH15 | `clarification-plan-gate.py` | PreToolUse AskUserQuestion, condicional/Claude-only | Obriga carregar contrato D[n] | **NÃO MIGRADO — BACKLOG B05** | Codex-first não tem a mesma surface; pergunta material continua governada pelo root sem gate universal. |
| OH16 | `ds-gate-posttool.sh` | PostToolUse write, condicional | Ratchet de cores/pares DS | **NÃO APLICÁVEL / BACKLOG B11** | Capability de UI do projeto, não verificador universal do loop. |
| OH17 | `subagent-release.sh` | PostTool/SubagentStop, default | Libera slot de agent | **PARCIAL** | Registry tem lease/release por identidade em memória; não mantém o ledger compartilhado/process-safe que o par throttle/release do Orion mantinha. |
| OH18 | `deliverable-scrub-gate.sh` | PostToolUse write, default | Banlist/jargão interno em deliverável | **NÃO APLICÁVEL / COMPÕE** | Política editorial do projeto; default global produz falsos positivos. |
| OH19 | `marathon-precompact.sh` | PreCompact, default | Persiste next action antes da compactação | **PARCIAL/ADAPTADO** | Hook empacotado grava capsule da run vinculada, mas não serializa EvidenceManifest/CheckpointManager. |
| OH20 | `completion-gate.py` | Stop, default | Bloqueia claim sem prova fresca | **PARCIAL/ADAPTADO** | Evidence/checkpoint/finalize controlam a run viva, mas não há Stop global nem persistência equivalente do manifest de prova. |
| OH21 | `clarification-stop-gate.py` | Stop, condicional | Bloqueia pergunta/handoff sem D[n] | **NÃO MIGRADO — BACKLOG B05** | A detecção lexical global já produziu falsos positivos; deve ser profile/run-scoped se voltar. |
| OH22 | `ui-evidence-gate.sh` | Stop, condicional | Exige manifest/PNG para UI | **NÃO MIGRADO — BACKLOG B04/B11** | A proof ladder aceita artefato visual, mas runner/profile Playwright não foi empacotado. |
| OH23 | `marathon-stop-gate.sh` | Stop, default | Impede encerrar checklist aberto | **NÃO MIGRADO — REJEITADO como Stop** | Uma run deve poder parar por no-progress, blocker ou boundary; estado parcial preserva retomada sem sequestrar a sessão. |
| OH24 | `reap-leaks.sh` | Stop, default | Mata Chromium/processos vazados | **NÃO APLICÁVEL / COMPÕE** | Process ownership é capability do executor/projeto, não razão para um Stop global. |
| OU01 | `marathon-locate.sh` | helper, não registrado | Resolve `ACTIVE` local/global/cross-repo | **NÃO MIGRADO — REJEITADO** | Registry exato substitui heurística “mais recente” e evita run de outra sessão. |
| OU02 | `provision-push.sh` | helper interativo, não registrado | Provisiona credencial/remote GitHub | **NÃO APLICÁVEL** | Plugin não gerencia credenciais/remote do projeto e não deve escrever configuração global. |

### Drift de registro Codex descoberto

No SHA auditado, `use_exploration_protocol=false` é default, o arquivo OH10 é condicional, mas o template Codex registra OH10 incondicionalmente. Um render Codex default pode, portanto, apontar para um script ausente. Esse é um defeito do Orion canônico; não é uma capability a migrar. O relatório usa a superfície pretendida e registra a divergência em vez de assumir que todo registro está funcional.

### Extensões da materialização Tengwar — não atribuir ao Orion canônico

O ambiente onde ocorreu o incidente não era um render puro do SHA doador. A
materialização Tengwar auditada tinha **23 registros e 21 mecanismos lógicos**;
alguns hooks canônicos condicionais estavam ausentes e havia uma extensão local.

| ID | Mecanismo/variante Tengwar | Relação com Orion | Destino no Gauntlet-Guto |
|---|---|---|---|
| TM01 | `.harness/memory/capture_stop.py` no `Stop` | **EXTENSÃO LOCAL**, não encontrada no Orion canônico 4b1ee8a | **REJEITADO síncrono:** substituído por enqueue pós-checkpoint + flush explícito/fail-open; Hindsight é feature nova. |
| TM02 | `clarification-stop-gate.py` no Codex | Adaptação local/Stop; Orion também possui `clarification-plan-gate.py` condicional na superfície Claude | **BACKLOG B05:** somente run-scoped/material se voltar, sem detecção lexical global. |
| TM03 | `ui-evidence-gate` ausente na materialização Codex observada | Capability condicional existe no Orion source | **BACKLOG B04/B11:** ausência local não significa inexistência canônica. |
| TM04 | `council-gate` em PreToolUse, PostToolUse e Stop | Mesmo mecanismo Orion multiplicado em três eventos | **REJEITADO no hot path:** um mecanismo lógico, apesar de três registros. |
| TM05 | Marathon `ACTIVE` global interferindo em outra sessão/repo | Comportamento do render/registry local, não nova feature | **SUBSTITUÍDO** por binding `repo + run + session` e resume literal. |

“Captura Hindsight no Stop” foi um problema real do Tengwar, mas não pode ser
atribuído ao Orion canônico sem esse rótulo.

## Orion's Belt — todas as regras Hookify

O manual chama a seção de “12 regras”, mas há 14 templates físicos. As duas extras são as regras de context graph. Há ainda um segundo drift: a prosa diz que cinco regras são sempre geradas, porém `web-dev-port` e `no-scaley-dropdown` dependem de flags UI; com defaults, só `bare-python`, `mass-sed` e `relative-cd` são renderizadas. Hookify é um motor externo do Claude Code; no Codex essas regras viram somente prosa.

| ID | Regra | Ação/condição | Estado Gauntlet-Guto | Razão |
|---|---|---|---|---|
| HF01 | `bare-python` | block em `python` sem `3` | **NÃO APLICÁVEL / COMPÕE** | Higiene de shell do projeto. |
| HF02 | `relative-cd` | warn em `cd` relativo | **NÃO APLICÁVEL / COMPÕE** | Regra de shell/runtime, não do loop. |
| HF03 | `mass-sed` | warn em `sed -i` em lote | **NÃO APLICÁVEL / COMPÕE** | Segurança editorial pode viver no host; não deve ser prompt/gate do core. |
| HF04 | `web-dev-port` | warn em dev server fora da porta canônica | **NÃO APLICÁVEL / COMPÕE** | Configuração da stack alvo. |
| HF05 | `no-scaley-dropdown` | warn em `scaleY` de overlay | **NÃO APLICÁVEL / COMPÕE** | Design-system/UI, não orchestration. |
| HF06 | `icones-lucide` | warn em biblioteca de ícones divergente | **NÃO APLICÁVEL / COMPÕE** | Decisão visual do projeto. |
| HF07 | `db-port-5432` | warn quando host usa porta interna do container | **NÃO APLICÁVEL / COMPÕE** | Topologia de banco do projeto. |
| HF08 | `<prefix>-prod-destroy` | block em remover/zerar serviço | **NÃO APLICÁVEL / COMPÕE** | Boundary destrutiva do deploy adapter, não do core. |
| HF09 | `<prefix>-prod-image-source` | block em imagem fora do registry | **NÃO APLICÁVEL / COMPÕE** | Política de supply/deploy local. |
| HF10 | `<prefix>-prod-prune` | block em prune de rollback | **NÃO APLICÁVEL / COMPÕE** | Política operacional local. |
| HF11 | `<prefix>-prod-push-latest` | warn para preservar tag anterior | **NÃO APLICÁVEL / COMPÕE** | Deploy/rollback local. |
| HF12 | `<prefix>-prod-update-monitor` | warn em janela de monitor inadequada | **NÃO APLICÁVEL / COMPÕE** | Semântica Swarm específica. |
| HF13 | `blast-radius-core` | guard em path core antes de diff | **NÃO APLICÁVEL / COMPÕE** | Pode ser capability externa do context graph; não foi vendorizada. |
| HF14 | `data-contract` | guard em padrão de write de dados | **NÃO APLICÁVEL / COMPÕE** | Regra de domínio do repositório. |

Nenhuma regra Hookify foi incorporada ao plugin. Essa ausência é deliberada: adicionar 14 guardas ambientes reintroduziria o mesmo custo global que motivou o projeto e ainda criaria dependência Claude-only.

## Orion's Belt — Git hooks

| ID | Hook | Comportamento Orion | Estado Gauntlet-Guto | Motivo |
|---|---|---|---|---|
| GH01 | `.githooks/pre-commit` | docs wiki lint, extra command opcional, README freshness dogfood e ref-integrity | **NÃO APLICÁVEL / COMPÕE** | O plugin não altera `core.hooksPath`; checks do próprio pacote ficam no validator/CI. |
| GH02 | `.githooks/pre-push` | Council remote authority sempre; suite/docs/slow gates condicionais | **NÃO APLICÁVEL / COMPÕE** | Push/deploy pertence à autorização do projeto; o Gauntlet não se torna credential manager. |

No Orion auditado, o teste de exploration ainda esperava ausência total de `pre-push` quando não havia suite, mas GH02 passou a existir sempre por causa da autoridade remota do Council. É outro drift entre implementação e teste, não motivo para migrar o hook.

## Orion's Belt — Council completo

O Orion contém duas representações diferentes que não devem ser somadas como uma única pipeline:

- o **Council materializado**, enforceado nos projetos instalados por `council_runtime.py` e `council-gate.py`;
- o **Control Graph dogfood**, engine provider-neutral de 11 nós usado para contratos/replay/evals do próprio Orion.

### Dez estágios do Council materializado

| ID | Estágio | Regra Orion | Estado Gauntlet-Guto | Decisão |
|---|---|---|---|---|
| CS01 | `ANCHOR` | Fixa pedido, mutation mode, SHA/worktree e execution graph | **MIGRADO-C/ADAPTADO** | Pedido + contract hash + boundaries permanecem; execution graph obrigatório não. |
| CS02 | `PHASE-PLAN` | Exige `planning-and-task-breakdown` por edge | **NÃO MIGRADO — REJEITADO como fase** | Planejamento de toda fase era overhead mesmo para um gap curto. |
| CS03 | `ITEM-PLAN` | Novo plano para cada item/fix/reentry | **NÃO MIGRADO — REJEITADO como gate** | `WorkPackage` pequeno substitui o documento/transition obrigatório. |
| CS04 | `SLICE` | Exige `incremental-implementation` e lista de arquivos | **ADAPTADO** | Pacote/ownership preservam o benefício sem evento obrigatório para toda edição. |
| CS05 | `VALIDATION` | Todos test IDs/classes, commands e file hashes devem coincidir | **ADAPTADO** | Proof contracts/evidence manifest preservam freshness e revisão; não exigem taxonomia universal de testes. |
| CS06 | `LOCAL-COMMIT` | Commit novo por slice validado | **PARCIAL** | Gauntlet preserva commits e associa checkpoints à evidência, mas não executa commit automático em Python. |
| CS07 | `QUALITY` | Reviewer independente, até 3 rodadas, reentry via ITEM-PLAN | **ADAPTADO** | Critic condicional substitui quality universal; thread pode ser reutilizada por finding-set. |
| CS08 | `SIMPLIFICATION` | Sempre entre quality e adversarial; pode pedir novo ITEM-PLAN | **NÃO MIGRADO — REJEITADO** | Simplificação só deve ocorrer quando é o maior gap, não como pedágio fixo. |
| CS09 | `ADVERSARIAL` | Segundo reviewer distinto, até 3 rodadas, reentry | **ADAPTADO/REDUZIDO** | Um critic separado basta quando material; segundo judge não é default. |
| CS10 | `DELIVERY` | Exige commits + quality/adversarial satisfeitos + manifest | **ADAPTADO** | `finalize` exige todos os critérios atuais PASS; publicação/remoto continuam fora do core. |

A cadeia fixa aparece em `orions-belt@4b1ee8a:templates/.harness/lib/council_runtime.py:22-34`; as reentradas e reviewers em `:132-267`. É aqui que o design transformava safeguards úteis em trabalho obrigatório.

### Onze nós do Control Graph dogfood

| ID | Nó | Papel | Estado Gauntlet-Guto |
|---|---|---|---|
| CG01 | `context` | Preparar contexto | **ADAPTADO** por definition/capsule/scout. |
| CG02 | `risk_router` | Escolher plan ou execute | **ADAPTADO** por risk/direct-first scheduler. |
| CG03 | `plan` | Produzir plano | **ADAPTADO** pela única definição aprovada. |
| CG04 | `plan_review` | SATISFEITO/REPLANEJAR/SABATINAR/BLOQUEADO | **NÃO MIGRADO como nó obrigatório**; mudança material volta a DRAFT/PLAN_READY. |
| CG05 | `human_input` | Resolver decisão | **ADAPTADO** pelo boundary de decisão material. |
| CG06 | `execute` | Executar | **MIGRADO-C** no root/worker callback. |
| CG07 | `execution_review` | SATISFEITO/CORRIGIR/BLOQUEADO | **ADAPTADO** por ladder + critic condicional. |
| CG08 | `proof` | PASS/FAIL/BLOQUEADO | **PARCIAL/ADAPTADO:** evidence/checkpoint decidem in-process; o proof manifest durável do Orion não foi portado. |
| CG09 | `done` | Terminal de sucesso | **MIGRADO-C** como `SATISFIED`. |
| CG10 | `pending` | Terminal por budget | **ADAPTADO** como `PARTIAL/STOPPED`; budget anchor durável não bloqueia release. |
| CG11 | `blocked` | Terminal externo | **MIGRADO-C** como blocker/backlog + resume condition. |

O Gauntlet-Guto não contém engine de DAG/reducer genérico. O scheduler escolhe uma próxima aresta útil; o root repete. Chamar o `SoloLoop` de “controller autônomo completo” seria overclaim.

### Quatro agentes do Council e quatro papéis do Gauntlet-Guto

| Orion | Autoridade original | Mapeamento atual | Diferença decisiva |
|---|---|---|---|
| `context-scout` | Exploração read-only antes da implementação | `gauntlet-scout` | Bounded scope/capsule; não é obrigatório em todo pacote. |
| `implementer` | Executa plano aprovado | `gauntlet-builder` ou root | Builder só nasce se delegação trouxer valor/independência. |
| `adversarial-reviewer` | Review de plano e execução, obrigatório por Council | `gauntlet-critic` | Critic é read-only, blind ao raciocínio e condicional. |
| `test-auditor` | Audita se gates/testes sustentam claims | verifier nativo; critic quando há julgamento | Não existe persona dedicada obrigatória. |
| — | — | `gauntlet-advisor` | Papel **NOVO** read-only para decisão técnica sem adquirir ownership. |

Todos os quatro TOMLs atuais proíbem child spawn. Essa depth-one policy evita fan-out recursivo sem depender de uma opção de config possivelmente inexistente no runtime.

## Orion's Belt — todos os 32 arquivos-fonte top-level de `.harness/lib`

São 25 arquivos default e sete condicionais: Understand (1), design-system (4)
e classname/UI (2). “32” é o máximo do template source, não o default de toda
instalação.

Esta é a superfície sob `templates/.harness/lib`; testes internos não entram na contagem.

| ID | Arquivo | Função Orion | Estado Gauntlet-Guto / motivo |
|---|---|---|---|
| HL01 | `_tooling_conf.py` | Lê config central do harness | **ADAPTADO** por [`config.py`](../../src/gauntlet_guto/config.py) e contract; sem 87 opções. |
| HL02 | `agent_swarm_ledger.py` | Ledger/slots do swarm com lock/cap/TTL | **PARCIAL:** AgentRegistry tem identidade/lease in-process, mas não cap, lock, TTL ou ledger compartilhado. |
| HL03 | `check-platform.sh` | Preflight Bash/coreutils/flock/Python | **NÃO APLICÁVEL** ao runtime Python 3.11+; clean-install smoke valida distribuição. |
| HL04 | `council_contract.py` | Contrato/schemas Council | **ADAPTADO** por RunContract/ProofContract. |
| HL05 | `council_evaluator.py` | Avalia resultados do Council | **NÃO MIGRADO — REJEITADO** o evaluator universal; critic condicional cobre julgamentos materiais. |
| HL06 | `council_git.py` | Estado/baseline/commit Git do Council | **PARCIAL** | Preservação Git existe; automação de commit/baseline não. |
| HL07 | `council_hooks.py` | Normaliza eventos para gate Council | **NÃO MIGRADO — REJEITADO** junto com o gate. |
| HL08 | `council_runtime.py` | Máquina fixa CS01–CS10 | **NÃO MIGRADO — REJEITADO**; substituída pelo scheduler pequeno. |
| HL09 | `council_scenarios.py` | Cenários/fixtures do Council | **NÃO APLICÁVEL**; J0–J5 testam o produto novo. |
| HL10 | `council_session.py` | Sessão/pointer do Council | **ADAPTADO** por binding triplo e SessionBindingRegistry. |
| HL11 | `docs_wiki_lint.py` | Wiki temporal/orphans/topologia | **NÃO APLICÁVEL / COMPÕE** | Política de docs do repo-alvo. |
| HL12 | `freshness-ack.sh` | Acknowledge de harness stale | **NÃO APLICÁVEL** | Plugin package manager substitui template freshness. |
| HL13 | `install_apply.py` | I/O fd-based, ownership, apply/rollback | **NÃO MIGRADO** | Distribuição mudou para plugin/wheel; store usa hardening próprio clean-room. |
| HL14 | `install_consent.py` | Consentimento por item do install plan | **NÃO MIGRADO** | Instalação do plugin é explícita e externa à run. |
| HL15 | `install_report.py` | INSTALL-REPORT auditável | **PARCIAL** | clean-install smoke/validator geram receipts, não relatório brownfield por path. |
| HL16 | `merge_docs.py` | Merge marked block/JSON/gitignore | **NÃO APLICÁVEL** | Plugin não reescreve docs/config do alvo. |
| HL17 | `mini_schema_validate.py` | Validação JSON Schema mínima | **ADAPTADO** | Dataclasses/parsers estritos e schemas do pacote; sem engine genérica. |
| HL18 | `objective_control.py` | Objective, execution graph, impact/evidence | **ADAPTADO** | Objective/hash/evidence permanecem; execution graph e impact ritual não. |
| HL19 | `pending_index.py` | Indexa docs pendentes | **NÃO APLICÁVEL / COMPÕE** | Wiki/documentação do alvo. |
| HL20 | `proof_evidence.py` | Executa commands e gera manifest de conclusão | **PARCIAL/ADAPTADO** | Evidence model existe; runner PROV genérico e sentinel não foram portados. |
| HL21 | `ref_integrity.py` | Detecta referências quebradas em rename/delete | **NÃO APLICÁVEL / COMPÕE** | Check de repo, não do scheduler. |
| HL22 | `scan_project.py` | Descobre stack/capabilities para install | **NÃO MIGRADO** | O plugin não faz render adaptativo do alvo. |
| HL23 | `set_hooks_path.sh` | Ativa/chains Git hooks | **NÃO APLICÁVEL** | Gauntlet não muta `core.hooksPath`. |
| HL24 | `sync_council.py` | Sincroniza contratos/personas do Council | **NÃO MIGRADO — REJEITADO** | Sem Council vendorizado. |
| HL25 | `validate_skills.py` | Valida skill packages | **ADAPTADO** por [`validate_package.py`](../../scripts/validate_package.py). |
| HL26 | `understand-apps-changed-files.sh` | Diff relativo do provider Understand | **NÃO APLICÁVEL / COMPÕE**. |
| HL27 | `ds-gate.sh` | Ratchet de token/hardcode | **NÃO APLICÁVEL / BACKLOG B11**. |
| HL28 | `ds-pair-eval.py` | Avalia par foreground/background | **NÃO APLICÁVEL / BACKLOG B11**. |
| HL29 | `ds-pairs-check.py` | Enforce pares/contraste | **NÃO APLICÁVEL / BACKLOG B11**. |
| HL30 | `ds_allowlist_filter.py` | Filtra allowlist do DS gate | **NÃO APLICÁVEL / BACKLOG B11**. |
| HL31 | `classname-miner-v2.mjs` | Mineração de classes UI | **NÃO APLICÁVEL / COMPÕE**. |
| HL32 | `classname-miner.mjs` | Miner legado/compatível de classes | **NÃO APLICÁVEL / COMPÕE**. |

### Quatorze schemas do Council

Fonte: `orions-belt@4b1ee8a:templates/.harness/schemas`. Eles são contratos da
topologia Council, não mais 14 features independentes.

| ID | Schema Orion | Estado Gauntlet-Guto | Motivo |
|---|---|---|---|
| OS01 | `adversarial-review-result` | **PARCIAL/ADAPTADO** | `CriticResult` tem PASS/FIX/ABSTAIN, mas não paridade do payload Council. |
| OS02 | `code-necessity-report` | **NÃO MIGRADO / COMPÕE** | Code necessity/simplification pode ser capability externa, não gate. |
| OS03 | `delivery-manifest` | **PARCIAL** | Run outcome/evidence in-process existem; manifest PROV durável equivalente não. |
| OS04 | `delivery-result` | **ADAPTADO/PARCIAL** | `SATISFIED/PARTIAL/STOPPED`, sem pipeline delivery Council. |
| OS05 | `execution-graph` | **NÃO MIGRADO — REJEITADO** | DAG fixo foi substituído por packages/scheduler policy. |
| OS06 | `execution-item-result` | **ADAPTADO** | `WorkResult` cobre artifact/revision/material drift por pacote. |
| OS07 | `item-plan-result` | **NÃO MIGRADO — REJEITADO como fase** | WorkPackage não exige plano documental por item. |
| OS08 | `local-commit-event` | **NÃO MIGRADO / COMPÕE** | Core não faz commit automático. |
| OS09 | `objective-impact` | **PARCIAL** | Objective/criteria são tipados; impacto/severidade/score delta não, ligado a B20. |
| OS10 | `phase-plan-result` | **NÃO MIGRADO — REJEITADO como fase** | Não há phase plan universal. |
| OS11 | `quality-review-result` | **PARCIAL/ADAPTADO** | Critic condicional possui payload menor. |
| OS12 | `simplification-result` | **NÃO MIGRADO / COMPÕE** | Simplification universal foi removida. |
| OS13 | `slice-event` | **PARCIAL/ADAPTADO** | WorkPackage/WorkResult existem, mas work lifecycle não é todo emitido no event store. |
| OS14 | `validation-event` | **PARCIAL/ADAPTADO** | EvidenceRecord cobre prova atual in-process; não há evento/manifest persistido equivalente. |

### Nove suites portáveis de `.harness/lib/tests`

| ID | Suite Orion | Destino |
|---|---|---|
| OT01 | `test_council_contract.py` | **NÃO MIGRADA como suite:** contratos novos têm testes próprios; não existe Council. |
| OT02 | `test_council_evaluation.py` | **SUBSTITUÍDA parcialmente** por critic/evidence tests. |
| OT03 | `test_council_pipeline.py` | **NÃO MIGRADA — REJEITADA** com pipeline Council. |
| OT04 | `test_council_runtime.py` | **NÃO MIGRADA — REJEITADA** com state machine fixa. |
| OT05 | `test_install_apply.py` | **NÃO APLICÁVEL:** distribuição mudou; clean-install smoke cobre o produto novo. |
| OT06 | `test_merge_docs.py` | **NÃO APLICÁVEL:** plugin não faz marked-block merge. |
| OT07 | `test_objective_control.py` | **ADAPTADA parcialmente** por contract/hash/boundary tests. |
| OT08 | `test_proof_evidence.py` | **PARCIALMENTE SUBSTITUÍDA** por evidence/checkpoint/stop tests, sem PROV runner. |
| OT09 | `test_scan_project.py` | **NÃO APLICÁVEL:** sem renderer brownfield/capability scan. |

### Vinte e seis suites autorais de `templates/tests`

Estas suites são **provas de regressão do harness**, não 26 features adicionais.
Elas estão enumeradas porque o pedido exige toda a superfície: a coluna central
nomeia o invariante que cada suite comprova e a última mostra se esse invariante
foi migrado, substituído, rejeitado ou ficou em backlog. Somá-las novamente aos
hooks/libs/gates inflaria o inventário por duplicação física.

| ID | Suite Orion | Invariante provado no Orion | Estado no Gauntlet-Guto / motivo |
|---|---|---|---|
| OI01 | `test_capability_readiness.sh` | Capability só é materializada quando configurada; zero seed plausível/inert | **ADAPTADO:** plugin explicit-only e validator; profiles opcionais continuam B11. |
| OI02 | `test_check_platform.sh` | Preflight detecta Bash/GNU/flock/Python ausente em vez de virar no-op | **SUBSTITUÍDO:** metadata Python ≥3.11, build e clean-install; não há runtime shell portátil equivalente. |
| OI03 | `test_codev_shared_memory.sh` | Claude e Codex compartilham instruções/lessons em arquivos do repo | **NÃO MIGRADO — BACKLOG B01:** produto é Codex-first; memória autoritativa continua local, não memory nativa de provider. |
| OI04 | `test_codex_parity.sh` | Render Codex tem skills/gates equivalentes e payload próprio é entendido | **SUBSTITUÍDO/PARCIAL:** Codex é superfície primária, não render secundário; paridade Claude/clarification permanece B01/B05. |
| OI05 | `test_contained_runtime_safety.sh` | Parser preserva caracteres e runtime contido resiste a path/symlink/process hazards | **ADAPTADO:** parser estrito, containment, `O_NOFOLLOW`, locks e testes do store/ledger/hooks. |
| OI06 | `test_context_graph.sh` | Routing do context graph é opt-in e não instala CLI externa | **NÃO APLICÁVEL / COMPÕE:** o root pode usar CodeGraph/LSP; core não renderiza ferramenta ou guard. |
| OI07 | `test_copier_update_e2e.sh` | Update Copier faz merge 3-way e expõe conflito real | **NÃO MIGRADO:** plugin/wheel substituem render brownfield; package update não reescreve docs do alvo. |
| OI08 | `test_copier_update_no_op.sh` | Update na mesma versão não deriva `answers.yml` | **NÃO APLICÁVEL:** não há questionário/answers Copier no produto novo. |
| OI09 | `test_council_merge.py` | Conteúdo/merge/i18n dos contratos e skills Council | **NÃO MIGRADO — REJEITADO:** Council e marked-block vendorizado foram removidos. |
| OI10 | `test_council_rendered_runtime.sh` | Council realmente renderizado executa sua máquina/contratos | **NÃO MIGRADO — REJEITADO:** J0–J5 provam a policy substituta. Esta suite também está ausente do `_exclude` nominal do Copier no SHA auditado e pode vazar ao render; é drift Orion, não capability. |
| OI11 | `test_ds_gate_hardening.sh` | Baseline/ratchet e glob de allowlist do design-system gate | **NÃO APLICÁVEL / BACKLOG B11:** profile DS não pertence ao core. |
| OI12 | `test_ds_pairs_oklch.sh` | Contraste OKLCH baixo falha, alto passa e formato não avaliável não fica verde | **NÃO APLICÁVEL / BACKLOG B11:** regra de UI/DS do projeto-alvo. |
| OI13 | `test_exploration_protocol.sh` | Routing task-start, pré-condição de clarificação e push gate sem artefato inerte | **PARCIAL/COMPÕE:** scout/Guto skills podem executar exploração; não há protocolo/push gate universal e clarification parity é B05. |
| OI14 | `test_git_doctor_hookspath.sh` | Detecta `.githooks` materializado mas inerte sem destruir hook manager | **NÃO APLICÁVEL:** plugin não instala Git hooks nem muda `core.hooksPath`. |
| OI15 | `test_gitignore_runtime_state.sh` | Todo estado escrito pelo harness está ignorado no repo consumidor | **MIGRADO/ADAPTADO:** preflight read-only exige `.gauntlet/` ignorado e nenhum path desse namespace rastreado antes da primeira captura/`start`; recusa sem gravar bytes ou editar política Git. |
| OI16 | `test_harness_freshness.sh` | Instalação absent/stale avisa uma vez e aceita acknowledge | **NÃO MIGRADO:** atualização pertence ao package/plugin manager; não há freshness hook por prompt. |
| OI17 | `test_harness_init_e2e.sh` | Render + merge próprio preserva conteúdo brownfield | **NÃO APLICÁVEL:** plugin não injeta marked blocks, AGENTS ou settings no alvo. |
| OI18 | `test_harness_install_brownfield_e2e.sh` | Bootstrap real preserva docs/settings/Husky e compõe hooks | **SUBSTITUÍDO:** clean-install prova zero mutação global/explicit-only; não existe merge brownfield. |
| OI19 | `test_harness_install_fail_closed.sh` | Installer rejeita symlink/escape e faz plan/apply/rollback seguro | **PARCIAL/ADAPTADO:** validator de archive + store path-safe; reconciler/rollback de install não existe. |
| OI20 | `test_hookify_dependency.sh` | Regras Hookify declaram o engine, inclusive em merge brownfield | **NÃO APLICÁVEL:** nenhum Hookify é distribuído; profiles são B11. |
| OI21 | `test_install_consent.sh` | Sem consentimento não escreve; plano itemizado e block-edit aparecem antes de overwrite | **SUBSTITUÍDO:** instalação do plugin é ação explícita e não reescreve conteúdo autoral do alvo. |
| OI22 | `test_install_report.sh` | Todo install emite decisões install/skip e flags | **PARCIAL/ADAPTADO:** validator/clean smoke emitem receipts técnicos, não relatório brownfield por arquivo. |
| OI23 | `test_request_anchor.sh` | Pedido verbatim captura ANCHOR/amendments e reinjeta nos dois runtimes | **MIGRADO-C/ADAPTADO:** inbox/anchor/capsule por repo+run+session; dual-runtime fica B01. |
| OI24 | `test_set_hooks_path_precommit.sh` | Integra com pre-commit framework sem clobber de `core.hooksPath` | **NÃO APLICÁVEL:** Gauntlet-Guto não instala Git hooks. |
| OI25 | `test_skill_runtime_parity.sh` | Council/adversarial e paths são simétricos Claude/Codex | **NÃO MIGRADO — BACKLOG B01:** uma skill Codex explícita é a surface atual. |
| OI26 | `test_ui_evidence_gate_bypass.sh` | Manifest/UI gate resiste a PNG forjado, delete, HTTP error e host indisponível | **NÃO MIGRADO — BACKLOG B04/B11:** browser proof continua capability do projeto/root, não gate Stop do core. |

### Fonte autoral de hooks e testes de dogfood

`engine/hooks` contém `marathon-locate.sh`, `subagent-throttle.sh` e quatro
suites (`test_clarification_gate.sh`, `test_marathon_locate.sh`,
`test_marathon_stop_gate.sh`, `test_subagent_throttle.sh`). São fontes/testes
doadores dos mesmos mecanismos já inventariados em OH14, OH21, OH23 e OU01;
não devem ser somados outra vez como features. Nenhum foi copiado. Os testes
Gauntlet cobrem binding/no-op/registry/independência, não paridade do shell.

### Outros artefatos de contrato e validação

| Artefato Orion | Estado Gauntlet-Guto | Motivo |
|---|---|---|
| `templates/scripts/validate_contract.py` | **ADAPTADO** por parser/dataclasses/schemas/validator locais. |
| `templates/verification/council-witness.json` | **NÃO MIGRADO** | Witness é específico do Council. |
| `.pre-commit-config.yaml` condicional | **NÃO APLICÁVEL / COMPÕE** | O plugin não altera o hook manager do alvo. |
| `playwright.visual.config.ts` condicional | **NÃO MIGRADO — B04/B11** | UI proof profile ainda não é distribuído. |

### Loop de manutenção recorrente

O Orion também tinha `loop.md.jinja` e o contrato `/loop` para manutenção
recorrente/ScheduleWakeup: wiki/ref-integrity, DS/classname, graph freshness e
stop conditions. Isso é distinto de Marathon e do Council.

**Estado:** **NÃO MIGRADO / COMPÕE**. O no-progress policy preserva apenas o
princípio de parada; Gauntlet-Guto não agenda manutenção nem carrega uma lista
global de rotinas. Um scheduler externo pode usar o plugin para uma run
explicitamente definida sem transformar `/loop` em default.

### Por que o instalador brownfield não foi migrado

O Orion precisava reconciliar dezenas de arquivos gerados dentro de um repositório existente; por isso tinha scratch render, dry-run, consentimento, manifest de ownership, merge semântico, lock, journal, rollback, symlink containment, `--preserve`, install report e chain de Git hooks. O Gauntlet-Guto instala uma skill/plugin e um wheel separados, sem materializar AGENTS, CLAUDE, hooks Git ou skills de domínio no alvo. Portar o reconciler inteiro aumentaria superfície e custo sem resolver uma necessidade atual.

O que foi preservado por outro meio: instalação explícita, validator de archive/manifest/licença, clean-install em ambiente isolado, zero mutação do `CODEX_HOME` global e storage local com I/O atômico/path-safe.

## Orion's Belt — engine, grafos e subsistemas

| ID | Subsistema engine | Comportamento Orion | Estado Gauntlet-Guto | Motivo/limite |
|---|---|---|---|---|
| OE01 | `engine/contract` | Schemas de review/ledger, prompt renderer, witness e validators | **ADAPTADO** | RunContract/ProofContract/strict parser/package validator; sem vocabulário Council. |
| OE02 | `engine/graph` | Council graph, reducer, event log, replay e transition validator | **NÃO MIGRADO — REJEITADO como engine genérica** | Events/store preservam durabilidade; scheduler não é DAG fixo. |
| OE03 | `engine/evals` | Golden cases e trajectory result schema | **PARCIAL/ADAPTADO** | J0–J5 e benchmark proxy; não há golden trajectory de modelos reais. |
| OE04 | `engine/evidence` | Evidence manifest/PROV, validator e report | **PARCIAL/ADAPTADO** | Evidence records/checkpoints existem como objetos in-memory; store, executor PROV e report duráveis equivalentes não. |
| OE05 | `engine/ingest` | Raw → manifest → validate/quarantine → curate | **NÃO APLICÁVEL / COMPÕE** | Corpus ingestion não é requisito do loop; Hindsight não substitui esse pipeline. |
| OE06 | `engine/integration` | Pipeline Council → Control → Evidence | **NÃO MIGRADO — REJEITADO** | Integração atual é root + policy objects, não Council pipeline. |
| OE07 | `engine/knowledge` | Provider contract, Understand adapter, graph validation | **NÃO APLICÁVEL / COMPÕE** | Ferramentas de conhecimento continuam provider-local do host. |
| OE08 | `engine/lint` | Wiki, pending index, README freshness, ref integrity | **PARCIAL** | Validator verifica links/manifests/archives do pacote; não governa docs do alvo. |
| OE09 | `engine/observability` | Trace JSONL correlacionado e redaction | **PARCIAL** | Events/benchmark existem; falta trace completo de agent/tool/critic/subscription. |
| OE10 | `engine/release_check.py` | Agregador fail-closed, bounded, provider-neutral | **ADAPTADO** | `validate_package.py`, pytest, benchmark, build, archive check e clean install; GitHub Actions é adapter. |

### Três grafos do Orion

| Grafo | Contrato Orion | Mapeamento atual |
|---|---|---|
| Control Graph | estado, transições, replay, budget de reviews, event dedupe | **PARCIAL/ADAPTADO:** contract/events/store/scheduler; sem reducer/DAG/replay de todas as side effects. |
| Knowledge Graph | IDs estáveis, edges tipadas, proveniência, tombstones, incremental=clean | **NÃO MIGRADO:** Hindsight é hint derivado, não code knowledge graph. |
| Evidence/Provenance Graph | claim → command/test → artifact/source, hashes e tempos | **PARCIAL/ADAPTADO:** evidence/checkpoint revision-scoped in-process; não é grafo PROV, persistência do manifest nem atestação externa. |

### Ingestão, evals e observabilidade

O corpus Firecrawl do Orion, a quarentena de conteúdo não confiável, os 134 registros medidos, knowledge parity, retrieval evals e trace backend são dogfood/infra do framework. Eles não foram copiados porque Gauntlet-Guto não mantém corpus próprio nem parser de código. Quando a run usa fontes web, a confiança/proveniência pertence ao proof contract e às ferramentas do root.

Os testes J0–J5 e o benchmark smoke substituem somente a parte diretamente relevante: fast lane, definição/hash, solo, adaptive, recovery e memória degradada. O benchmark faz zero model/network calls e não prova token, quota, custo ou superioridade.

## Orion's Belt — todos os 21 release gates

Fonte: `orions-belt@4b1ee8a:engine/release_check.py:31-53`. Estes gates validam o produto Orion; eles nunca foram 21 hooks de runtime.

| ID | Gate | O que valida no Orion | Equivalente Gauntlet-Guto | Decisão |
|---|---|---|---|---|
| RG01 | `contract` | Schemas/skills/witness do Council | parser, contract tests e package validator | **ADAPTADO**. |
| RG02 | `graph_schema` | YAML/JSON do Control Graph | nenhum | **NÃO MIGRADO — REJEITADO** junto com DAG fixo. |
| RG03 | `graph_tests` | reducer/transições/replay | events/store/scheduler tests cobrem partes | **PARCIAL**, sem equivalência de graph engine. |
| RG04 | `evals` | Executa golden trajectories | benchmark smoke/J0–J5 | **ADAPTADO/PARCIAL**, sem model eval. |
| RG05 | `eval_tests` | Testa o eval runner | benchmark contract tests | **ADAPTADO** para o escopo menor. |
| RG06 | `observability_tests` | Trace/correlation/redaction | events e benchmark tests | **PARCIAL**; B02/B09. |
| RG07 | `knowledge_tests` | Provider/graph knowledge | nenhum | **NÃO APLICÁVEL / COMPÕE**. |
| RG08 | `ingest_tests` | Manifest/quarantine/curation | nenhum | **NÃO APLICÁVEL / COMPÕE**. |
| RG09 | `corpus_freshness` | Freshness do corpus externo | nenhum | **NÃO APLICÁVEL / COMPÕE**. |
| RG10 | `proof_tests` | proof_evidence runner/manifest | evidence/checkpoint/stop tests | **PARCIAL/ADAPTADO:** lógica local testada, sem runner/manifest PROV durável. |
| RG11 | `evidence_tests` | Evidence graph/manifest | evidence/checkpoint tests | **PARCIAL/ADAPTADO:** objetos in-memory, sem graph/store equivalente. |
| RG12 | `integration_tests` | Council pipeline end-to-end | J0–J5 | **ADAPTADO** para o novo fluxo, não equivalência do Council. |
| RG13 | `schema_negative_tests` | Payload inválido deve falhar | strict CLI/contracts/distribution tests | **ADAPTADO**. |
| RG14 | `template_python` | Python nos renders Copier | hook/core/package tests | **ADAPTADO**; não há Copier. |
| RG15 | `template_shell` | 25 shell suites do render/install | nenhum shell render suite | **NÃO APLICÁVEL**; plugin hooks são Python. |
| RG16 | `docs` | Wiki temporal/orphans/topologia | link validation e docs contract | **PARCIAL**. |
| RG17 | `readme_freshness` | Recalcula números promocionais | teste contratual deste inventário | **ADAPTADO somente para contagens críticas do relatório:** não é um linter promocional genérico. |
| RG18 | `references` | Ref integrity em rename/delete | validator de links locais | **PARCIAL**; não faz análise Git staged equivalente. |
| RG19 | `template_boundary` | Separa source/template/output | archive/package boundary tests | **ADAPTADO**. |
| RG20 | `distribution_boundary` | Distribuição não inclui artefatos indevidos | archive validator/clean-install | **ADAPTADO**. |
| RG21 | `diff_check` | `git diff --check` | nenhum gate CI dedicado | **NÃO MIGRADO como gate:** o root pode rodar manualmente, mas o workflow atual não o executa. |

O release gate canônico do Orion não estava verde no snapshot auditado porque RG17 detectou 23 versus 24 hooks. Isso reforça a regra central deste relatório: gate verde ou claim de README não substitui inventário do código real.

## Orion's Belt — catálogo completo de skills

### 19 skills do núcleo metodológico/operacional

| Skill Orion | Estado Gauntlet-Guto | Motivo/mapeamento |
|---|---|---|
| `adversarial-review` | **ADAPTADO** | Critic condicional preserva revisão independente sem loop universal. |
| `clarification-plan` | **NÃO MIGRADO — BACKLOG B05 / COMPÕE** | Pode ser usada pelo root; não é empacotada/gateada. |
| `code-review-and-quality` | **COMPÕE** | Capability externa; não é estágio fixo. |
| `code-simplification` | **COMPÕE** | Capability externa; simplificação universal foi rejeitada. |
| `deliverable-contract` | **ADAPTADO** | RunContract/hash/proof contracts substituem o contrato de entrega. |
| `git-delivery` | **NÃO APLICÁVEL / COMPÕE** | Push/PR/merge ficam no projeto/host. |
| `grill-me` | **COMPÕE** | Pode ajudar definição material, mas não é requisito do plugin. |
| `harness-init` | **NÃO MIGRADO** | Marketplace/plugin substitui render guiado. |
| `incremental-implementation` | **ADAPTADO/COMPÕE** | WorkPackage é pequeno; skill externa pode executar. |
| `interview-me` | **COMPÕE** | Definition pode usar entrevista, sem fase obrigatória. |
| `marathon` | **MIGRADO-C/ADAPTADO** | Run store/capsule/recovery isolados substituem ACTIVE global/Stop. |
| `master-plan` | **COMPÕE** | Plano aprovado pode vir dessa skill; não é dependency do core. |
| `planning-and-task-breakdown` | **ADAPTADO/COMPÕE** | WorkPackages substituem fase/item plan obrigatórios. |
| `prova-de-conclusao` | **ADAPTADO/PARCIAL** | Evidence/finalize preservam verdade; sentinel/PROV runner não. |
| `ref-integrity` | **NÃO APLICÁVEL / COMPÕE** | Check de repositório. |
| `repo-wiki-curator` | **NÃO APLICÁVEL / COMPÕE** | Curadoria de docs. |
| `test-driven-development` | **COMPÕE** | Método de builder, não invariante de todo loop. |
| `verify` | **ADAPTADO/COMPÕE** | Verifier ladder pode usar a skill existente. |
| `<project>-delivery-council` | **NÃO MIGRADO — REJEITADO como default** | É precisamente a topologia removida; profile futuro poderia compor, mas não é core. |

### 13 skills Claude especializadas de segurança/auditoria/documentação

Todas são **NÃO APLICÁVEL / COMPÕE**: podem ser chamadas pelo root quando o critério/risco pedir, mas não são vendorizadas nem fases obrigatórias.

| ID | Skill | Papel |
|---|---|---|
| SK20 | `agentic-actions-auditor` | Audita Actions agentic. |
| SK21 | `audit-context-building` | Contexto granular para auditoria. |
| SK22 | `codeql` | SAST CodeQL. |
| SK23 | `curate-long-context` | Curadoria de contexto longo. |
| SK24 | `diataxis` | Documentação Diátaxis. |
| SK25 | `fp-check` | Validação de falso positivo. |
| SK26 | `insecure-defaults` | Defaults inseguros. |
| SK27 | `owasp-security` | Auditoria OWASP. |
| SK28 | `sarif-parsing` | Parse SARIF. |
| SK29 | `semgrep` | SAST Semgrep. |
| SK30 | `semgrep-rule-creator` | Criação de regras. |
| SK31 | `supply-chain-risk-auditor` | Risco de dependências. |
| SK32 | `variant-analysis` | Busca de variantes. |

### 11 skills condicionais de operação/domínio

| ID | Skill | Estado Gauntlet-Guto | Por quê |
|---|---|---|---|
| SK33 | `run-<project>` | **NÃO APLICÁVEL / COMPÕE** | Stack local do alvo. |
| SK34 | `understand-apps-incremental` | **NÃO APLICÁVEL / COMPÕE** | Provider Understand. |
| SK35 | `deploy-<prefix>` | **NÃO APLICÁVEL / COMPÕE** | Deploy Swarm e credenciais. |
| SK36 | `star-schema-dw` | **NÃO APLICÁVEL / COMPÕE** | Domínio data warehouse. |
| SK37 | `exploration-protocol` | **PARCIAL/COMPÕE** | Definition exige exploração, mas não inclui essa skill. |
| SK38 | `ui-evidence` | **NÃO MIGRADO — BACKLOG B04/B11** | Proof visual genérico não empacotado. |
| SK39 | `ai-ui-dev` | **NÃO APLICÁVEL / COMPÕE** | UI instrumentation. |
| SK40 | `classname-token-workflow` | **NÃO APLICÁVEL / COMPÕE** | Design-token workflow. |
| SK41 | `prototype-dashboard-builder` | **NÃO APLICÁVEL / COMPÕE** | Domínio UI/protótipo. |
| SK42 | `responsive-design` | **NÃO APLICÁVEL / COMPÕE** | Domínio UI. |
| SK43 | `ui-component-playbook` | **NÃO APLICÁVEL / COMPÕE** | Domínio UI. |

O Codex Orion renderiza **16 skills default** e pode chegar a **21** com `run`, `deploy`, `exploration`, `ui-evidence` e `understand` condicionais. O catálogo Claude chega a 43 porque inclui os contratos especializados e UI/Hookify. Gauntlet-Guto não alega paridade de catálogo: publica uma skill orquestradora e quatro especialistas project-local.

### Fontes compartilhadas das skills

Os 43 templates Claude e 21 Codex máximos não representam 64 implementações
independentes. `templates/.harness/skills-shared` contém **19 diretórios e 42
arquivos** usados como fonte comum/seletores pelo Copier. Entre eles,
`objective-control/CONTROL.en.md.jinja` e `CONTROL.pt.md.jinja` são fragmentos
incorporados no Council, não uma 44ª skill pública.

**Destino:** **NÃO MIGRADO como renderer; ADAPTADO como princípio clean-room.**
Gauntlet-Guto mantém uma única skill portátil e referências curtas, sem duplicar
conteúdo por provider. `PROVENANCE.json` continua afirmando `copied_files: []`.

## Orion's Belt — configuração e distribuição

As 87 chaves Copier são listadas por família para não esconder nenhuma configuração atrás de “etc.”.

| Família | Chaves no Orion | Estado Gauntlet-Guto |
|---|---|---|
| Identidade/remote (8) | `project_name`, `project_root`, `client_name`, `client_product_name`, `client_org_slug`, `owner_name`, `git_remote_owner`, `git_remote_url` | **NÃO APLICÁVEL:** plugin detecta repo; não renderiza branding/client. |
| Runtime/idioma (5) | `harness_language`, `use_claude`, `use_codex`, `use_antigravity`, `use_hookify` | **PARCIAL:** Codex-first; Claude B01; sem Antigravity/Hookify/i18n. |
| Clarificação/run commands (5) | `use_clarification_gate`, `harness_run_command`, `harness_run_health_command`, `harness_run_stop_command`, `harness_pre_commit_extra_command` | **BACKLOG/COMPÕE:** B05/B11; comandos pertencem ao alvo. |
| Push/tests (3) | `harness_pre_push_test_command`, `harness_pre_push_slow_command`, `harness_pre_push_slow_probe` | **NÃO APLICÁVEL / COMPÕE**. |
| Dev/MCP ports (10) | `harness_dev_api_port`, `harness_dev_web_port`, `harness_dev_collab_port`, `harness_dev_db_port`, `harness_dev_db_internal_port`, `harness_dev_redis_port`, `harness_reserved_ports`, `harness_mcp_db_dev_port`, `harness_mcp_proxy_image`, `harness_mcp_db_prod_port` | **NÃO APLICÁVEL** ao core. |
| Produção (8) | `has_prod_stack`, `prod_deployment_driver`, `prod_stack_prefix`, `prod_protected_services`, `prod_registry_url`, `prod_public_web_url`, `prod_public_api_url`, `prod_host_name` | **NÃO APLICÁVEL / COMPÕE** com boundaries/deploy skill do alvo. |
| Agents/context budgets (13) | `harness_subagent_max_concurrent`, `harness_subagent_slot_stale_minutes`, `harness_lessons_inject_max_lines`, `harness_ui_evidence_skip_ttl_seconds`, `harness_ui_evidence_themes`, `harness_reap_chromium_max_age_seconds`, `harness_runaway_cpu_pct`, `harness_runaway_min_age_seconds`, `harness_marathon_max_blocks_without_progress`, `harness_marathon_stale_days`, `harness_plan_review_max`, `harness_execution_review_max`, `harness_adversarial_reviewer_model` | **ADAPTADO em parte:** registry/no-progress; sem review rounds/model pin/UI/reaper. |
| Codex (3) | `harness_codex_max_threads`, `harness_codex_max_depth`, `harness_codex_project_doc_max_bytes` | **NÃO MIGRADO:** plugin não altera config global/projeto; depth-one é policy nos agents. |
| Docs/paths (14) | `harness_docs_dir`, `harness_docs_topology`, `harness_docs_topology_enforce`, `harness_docs_categories_override`, `harness_lessons_file`, `harness_runs_dir`, `harness_evidence_dir`, `harness_ignored_tool_dirs`, `harness_skills_dir`, `harness_required_skills`, `harness_codex_agents_dir`, `harness_codex_config_path`, `harness_council_skill_name`, `harness_reference_index` | **NÃO APLICÁVEL/ADAPTADO:** layout interno fixo do plugin/store; sem wiki renderer. |
| Understand/context graph (5) | `harness_understand_apps_root`, `harness_graph_refresh_threshold`, `use_context_graph`, `harness_core_paths`, `harness_data_write_patterns` | **NÃO APLICÁVEL / COMPÕE**. |
| Exploration/docs entry (2) | `use_exploration_protocol`, `harness_entry_docs` | **PARCIAL/COMPÕE**; sem gate empacotado. |
| E2E (3) | `has_e2e`, `e2e_admin_email`, `e2e_admin_password_env_var` | **NÃO APLICÁVEL:** proof contract do alvo declara o comando/credencial necessária. |
| Capabilities (7) | `use_ui_evidence`, `use_icon_guard`, `use_ds_gate`, `use_ui_skills`, `use_data_warehouse`, `harness_web_app_dir`, `use_github_ci` | **BACKLOG/COMPÕE:** B04/B11; CI do próprio pacote existe. |
| Pre-commit framework (1) | `use_pre_commit_framework` | **NÃO APLICÁVEL:** não instala Git hooks. |

A soma das famílias é 87. Essa parametrização não foi “esquecida”; foi removida porque o produto novo não renderiza um framework inteiro dentro de cada repositório.

### Feature de instalação/update por feature

| Feature Orion | Estado Gauntlet-Guto | Motivo |
|---|---|---|
| Copier template | **SUBSTITUÍDO** por plugin marketplace + wheel. |
| `harness-install.sh` | **NÃO MIGRADO**; não há reconciliação brownfield. |
| Platform preflight | **ADAPTADO** por Python requirement e clean-install smoke. |
| Scratch render | **NÃO APLICÁVEL**. |
| `--dry-run` / `--plan-json` | **NÃO APLICÁVEL** à instalação; definition `DRAFT` cumpre papel diferente. |
| Consentimento por path | **NÃO APLICÁVEL**; plugin install é uma ação explícita única. |
| Ownership hashes | **ADAPTADO** para contract/artifacts/package, não arquivos do alvo. |
| Marked-block merge | **NÃO APLICÁVEL**. |
| JSON/settings merge | **NÃO APLICÁVEL**. |
| `.gitignore` merge | **NÃO APLICÁVEL**. |
| Lock/journal/rollback | **ADAPTADO** somente no RunStore/outbox, não no install do alvo. |
| Symlink/path containment | **MIGRADO-C** no store/ledger/binding; archive validator no package. |
| `--preserve` collisions | **NÃO APLICÁVEL**. |
| No automatic prune/orphan preservation | **MIGRADO como princípio:** nada apaga commits/worktree/repo; plugin upgrade governa seus arquivos. |
| INSTALL-REPORT | **PARCIAL:** validator/clean-smoke output, não itemização brownfield. |
| Rerun pinned installer/update | **SUBSTITUÍDO** por upgrade do marketplace/wheel. |
| Hook trust | **ADAPTADO:** Codex exige trust explícito por hash para os 3 hooks do plugin. |
| Dual runtime | **PARCIAL:** Codex; Claude B01. |
| Inglês/português Jinja | **NÃO MIGRADO:** Orion tem 18 arquivos centrais `templates/.harness/i18n` em pares EN/PT, além de variantes localizadas em `skills-shared`; Gauntlet-Guto mantém a skill em inglês e conversa pode ser em português. |
| Proveniência/licenças | **MIGRADO-C:** MIT + `PROVENANCE.json` + `THIRD_PARTY_LICENSES.md`. |

### Configuração meta e runtime derivado

As 87 chaves acima são respostas do usuário, não toda a configuração do
produto. O Orion também possui:

| Camada | Conteúdo | Estado Gauntlet-Guto |
|---|---|---|
| Metaconfig Copier | `_subdirectory`, `_answers_file`, versão mínima, `_exclude`/selectors e `_tasks` de pós-render | **SUBSTITUÍDA** pelo manifest/marketplace/build do plugin. |
| Answers persistidas | `templates/{{ _copier_conf.answers_file }}.jinja` para update reproduzível | **NÃO MIGRADO:** não há render brownfield. |
| Runtime derivado | `harness.conf.jinja`, 177 linhas, incluindo paths/dirs calculados como PID registry, ledger e defaults DS | **PARCIAL/ADAPTADO:** o package tem config/dataclasses locais; não gera config de stack/capabilities do alvo. |
| Ativação pós-render | `_tasks` executa setup e tenta ativar/chaining de Git hooks | **NÃO MIGRADO / NÃO APLICÁVEL:** instalação do plugin não muda `core.hooksPath`. |

## Gauntlet-Guto — inventário completo da implementação atual

Esta é a superfície que existe no código, não a arquitetura desejada. O root do
Codex executa o trabalho; o pacote Python decide, persiste e valida. A coluna
“origem” descreve a linhagem do comportamento, não cópia de código.

| ID | Superfície implementada | Evidência no checkout | Origem e decisão | Limite honesto |
|---|---|---|---|---|
| GG01 | Manifest do plugin + marketplace | [`.codex-plugin/plugin.json`](../../.codex-plugin/plugin.json), [`.agents/plugins/marketplace.json`](../../.agents/plugins/marketplace.json) | **NOVO:** distribuição Codex sem Copier brownfield. | Plugin e wheel são pacotes diferentes. |
| GG02 | Ativação somente explícita | [`openai.yaml`](../../skills/gauntlet-guto/agents/openai.yaml), linhas 1–7; [`SKILL.md`](../../skills/gauntlet-guto/SKILL.md), linhas 1–26 | **ADAPTADO** de Boundary + correção da globalidade Orion. | Prompt comum não ativa nem recebe contexto; ainda executa o classificador local obrigatório para captura verbatim (B28). |
| GG03 | Definition → `PLAN_READY` → hash exato → `ACTIVE` | [`definition.md`](../../skills/gauntlet-guto/references/definition.md); [`cli.py`](../../src/gauntlet_guto/cli.py), linhas 321–464 | **ADAPTADO** de Guto Plan, anchor Orion e Objective/Metric/Boundary; `RunStore.approve_contract()` é a única API que cria `DRAFT → ACTIVE` e grava o receipt `approved_hash + approved_version + approved_at`. | Não existe aprovação por UI; é contrato/CLI + instrução da skill. Estados `PARTIAL`, `STOPPED` e `SATISFIED` preservam o receipt; amendment limpa-o e volta a `DRAFT`. |
| GG04 | Seis comandos CLI | [`cli.py`](../../src/gauntlet_guto/cli.py), linhas 504–569 | **NOVO:** `start`, `define`, `approve`, `activate`, `status`, `list`. | Não existe `run`, `pause`, `cancel` ou model runner autônomo. |
| GG05 | Contrato versionado e JSON canônico SHA-256 | [`contracts.py`](../../src/gauntlet_guto/contracts.py), linhas 79–88 e 194–285 | **MIGRADO-C/ADAPTADO** do anchor/contract Orion + Definition Card. | `critic_required` não é campo do contrato; B18. |
| GG06 | Critério com proof type, procedure e success condition | [`contracts.py`](../../src/gauntlet_guto/contracts.py), linhas 91–150 | **ADAPTADO** de Metric/Verifier e prova de conclusão. | Não há failure predicate tipado separado; falha vem do verificador/evidence. |
| GG07 | Fronteiras `in_scope`, `out_of_scope`, `constraints` | [`contracts.py`](../../src/gauntlet_guto/contracts.py), linhas 153–191 | **PARCIAL/ADAPTADO** de Boundary. | O envelope é registrado e hash-bound, mas ações irreversíveis ainda dependem do runtime/política do projeto para enforcement real. |
| GG08 | Schemas públicos de contract/state/evidence | [`run.schema.json`](../../schemas/run.schema.json), [`state.schema.json`](../../schemas/state.schema.json), [`evidence.schema.json`](../../schemas/evidence.schema.json) | **NOVO:** interoperabilidade provider-neutral e approval receipt durável condicionado ao status. | Schema não transforma o root em executor. |
| GG09 | Store multi-run atômico | [`store.py`](../../src/gauntlet_guto/store.py), linhas 154–368 | **MIGRADO-C/ADAPTADO** de Marathon/Control state. | Contract + state de amendment ainda não têm commit multi-file único; B15. |
| GG10 | Contenção de path, rejeição de symlink, `O_NOFOLLOW`, fsync e locks | [`store.py`](../../src/gauntlet_guto/store.py), linhas 42–151; [`request_ledger.py`](../../src/gauntlet_guto/request_ledger.py) | **NOVO hardening** motivado pelo installer/runtime Orion. | Protege storage gerenciado; não é sandbox geral do Codex. |
| GG11 | Event log sequencial por run/session + approval receipt no state | [`events.py`](../../src/gauntlet_guto/events.py); [`store.py`](../../src/gauntlet_guto/store.py) | **MIGRADO-C/ADAPTADO** do event ledger Orion: `contract.approved` e os três campos do `state.json` precisam concordar; `save_state()` não pode fabricar aprovação. | A transição escreve evento e state em duas operações; crash consistency multi-file continua B15. Work/evidence não são todos journalizados automaticamente. |
| GG12 | Identidade `repo + run + session` | [`binding.py`](../../src/gauntlet_guto/binding.py); [`hook_runtime.py`](../../src/gauntlet_guto/hook_runtime.py), linhas 106–187 | **MIGRADO-C/ADAPTADO** da correção do singleton Marathon. | Reattach de thread entre sessões é B08. |
| GG13 | Inbox sequencial, anchor imutável, amendments e receipt | [`request_ledger.py`](../../src/gauntlet_guto/request_ledger.py); [`hook_runtime.py`](../../src/gauntlet_guto/hook_runtime.py), linhas 190–335 | **MIGRADO-C/ADAPTADO** de request-ledger/reinject Orion. | `captured|failed|closed`, hashes/contagem e janela explícita evitam captura indefinida; prompt verbatim ainda pode conter segredo, então redaction/deletion é B13. |
| GG14 | Três hooks vinculados à run | [`hooks.json`](../../hooks/hooks.json), linhas 1–40 | **ADAPTADO:** `UserPromptSubmit`, `PreCompact`, `SessionStart`. | Sem `Stop`, `PreToolUse`, `PostToolUse`, doctors, Council ou gate universal. `UserPromptSubmit` roda como processo local em todo prompt porque o Codex ignora matcher nesse evento; a amostra local de 30 execuções teve mediana aproximada de 46 ms, não um SLA (B28). |
| GG15 | Hook fail-open para conversa, fail-closed para anchor hookado | [`_entrypoint.py`](../../hooks/_entrypoint.py); [`hook_runtime.py`](../../src/gauntlet_guto/hook_runtime.py), linhas 190–671 | **NOVO/ADAPTADO:** ordinary prompt executa o processo, mas retorna sem state/output/network/model/spawn; exceção em fluxo explícito grava receipt redigido `failed`. | CLI direto sem hook continua suportado, mas um fluxo explicitamente observado não pode criar draft com receipt ausente/falho/divergente; B24 foi fechado por regressão e zero-processo permanece B28. |
| GG16 | Capsule curta de recovery | [`capsule.py`](../../src/gauntlet_guto/capsule.py), linhas 16–157 | **PARCIAL/ADAPTADO** de precompact/reinject. | O modelo suporta refs/gaps/next action, mas o wiring atual não serializa checkpoint/evidence e gera gaps genéricos salvo SATISFIED; B21. |
| GG17 | `WorkPackage` tipado | [`packages.py`](../../src/gauntlet_guto/packages.py), linhas 9–45 | **ADAPTADO** da decomposição Gauntlet. | Pacotes vivem em memória; não há DAG persistente ou CLI de pacote. |
| GG18 | Delta de progresso material | [`progress.py`](../../src/gauntlet_guto/progress.py), linhas 8–30 | **NOVO/ADAPTADO** de diminishing returns. | O caller precisa reportar deltas honestamente. |
| GG19 | Scheduler direct-first | [`scheduler.py`](../../src/gauntlet_guto/scheduler.py), linhas 14–110 | **ADAPTADO** do lead Gauntlet, substitui Council. | Prioridade é hard-gap/menor tempo, não maior impacto tipado; B20. |
| GG20 | Fan-out somente após claim pairwise validada | [`independence.py`](../../src/gauntlet_guto/independence.py), linhas 22–218 | **ADAPTADO** de Gauntlet + lição Claude of Duty. | Confia em paths/resources/state/decisions declarados pelo caller e overlap textual; não observa o workspace, canonicaliza path ou cria worktree. Dependencies só ajudam o check, não tornam packages READY. |
| GG21 | Capsules de specialist limitadas | [`agents/capsule.py`](../../src/gauntlet_guto/agents/capsule.py), linhas 12–102 | **ADAPTADO** de context engineering/prompt stability. | É um pacote de referências, não garantia de cache hit do provider. |
| GG22 | Quatro papéis depth-one | [`agents/roles.py`](../../src/gauntlet_guto/agents/roles.py), [`.codex/agents`](../../.codex/agents) | **ADAPTADO** de builder/critic Gauntlet e agentes Orion. | TOMLs são project-local; o plugin portátil não os instala como custom agents. |
| GG23 | Registry com `DIRECT/RESUME/SPAWN` e lease | [`agents/registry.py`](../../src/gauntlet_guto/agents/registry.py), linhas 33–259 | **NOVO/ADAPTADO** para reuso in-process de subagent por run/session/role/scope/objective/rubric/finding-set. | Não compara ownership/criteria/artifact refs, não calcula fingerprint, não impõe cap/TTL e não reanexa após restart. |
| GG24 | Critic condicional e deduplicado | [`critic.py`](../../src/gauntlet_guto/critic.py), linhas 19–238; [`critic-policy.md`](../../skills/gauntlet-guto/references/critic-policy.md) | **ADAPTADO** do critic Gauntlet; rejeita Council fixo. | `EXPLICIT_REQUIRED` não está no RunContract; finding-set é obrigatório; pending/assessed é in-memory e não tem cancel/reset se dispatch morrer; B18/B21. |
| GG25 | Critic não pode apagar hard failure | [`critic.py`](../../src/gauntlet_guto/critic.py), linhas 217–238 | **NOVO/ADAPTADO** de verifier-first. | O critic continua não determinístico; serve apenas aos eixos declarados. |
| GG26 | Evidence hard/soft ligada à revisão | [`evidence.py`](../../src/gauntlet_guto/evidence.py), linhas 12–121 | **PARCIAL/ADAPTADO** de proof/evidence Orion e artifact inspection Gauntlet. | Strings/timestamp/artifact/input revision são declarados pelo host; o objeto não verifica existência/hash nem persiste o manifest. |
| GG27 | Best-known e aceitação por `(run, contract, revision, criterion)` | [`checkpoint.py`](../../src/gauntlet_guto/checkpoint.py), linhas 12–149 | **NOVO/ADAPTADO:** package checkpoints e evidência são isolados por `run_id + contract_hash`; hard FAIL atual vale dentro desse escopo, PASS colateral de candidato rejeitado não entra e recheck PASS aceito pode limpar o FAIL. | Ledger está em memória; timeout posterior preserva o melhor PASS anterior como `PARTIAL`, mas reiniciar o processo ainda perde o ledger granular (B21). |
| GG28 | Stop por all-pass, boundary ou no-progress | [`stop.py`](../../src/gauntlet_guto/stop.py), linhas 29–105 | **PARCIAL/ADAPTADO** do stop Gauntlet. | Finalize recebe o reason e NoProgressTracker é host-composed; não detecta boundary nem estratégia nova sozinho. |
| GG29 | `SoloLoop` para uma aresta work → verify → checkpoint | [`loop.py`](../../src/gauntlet_guto/loop.py), linhas 88–319 | **NOVO/ADAPTADO:** prova a fast/solo lane sem spawn obrigatório. | Não é loop autônomo completo: cada chamada executa um pacote; repetição/fan-out/critic ficam no root; B21. |
| GG30 | Backlog/drift explícito no outcome | [`backlog.py`](../../src/gauntlet_guto/backlog.py); [`stop.py`](../../src/gauntlet_guto/stop.py) | **MIGRADO-C** da boa prática Orion/Marathon. | É modelo local; publicação/owner do backlog segue o projeto. |
| GG31 | Adapter read-only das quatro Guto Skills | [`adapters/guto.py`](../../src/gauntlet_guto/adapters/guto.py), linhas 10–76; [`phase-routing.md`](../../skills/gauntlet-guto/references/phase-routing.md) | **ADAPTADO:** capability routing, não pipeline fixa. | Apenas descobre/nomeia; não invoca skills, modelos ou subprocessos. |
| GG32 | Config de memória opt-in/loopback/bounded | [`config.py`](../../src/gauntlet_guto/config.py), linhas 10–45 | **NOVO:** integração Hindsight pedida pelo dono. | Não há toggle CLI; B03/B13. |
| GG33 | Recall fail-open, strict tags, timeout e breaker | [`memory/facade.py`](../../src/gauntlet_guto/memory/facade.py), linhas 18–164; [`circuit_breaker.py`](../../src/gauntlet_guto/memory/circuit_breaker.py) | **NOVO/ADAPTADO** da recomendação Hindsight de recall no hot path. | É API host-composed; o “max_tokens” é aplicado como bytes UTF-8 e o breaker não tem half-open/cooldown. |
| GG34 | Transporte MCP Hindsight local | [`hindsight_mcp.py`](../../src/gauntlet_guto/memory/transports/hindsight_mcp.py), linhas 29–202 | **NOVO:** JSON-RPC Streamable HTTP, sem process/model spawn. | Somente loopback; disponibilidade do servidor é externa. |
| GG35 | Retain/outbox via curation + SQLite | [`policy.py`](../../src/gauntlet_guto/memory/policy.py), [`outbox.py`](../../src/gauntlet_guto/memory/outbox.py), [`flusher.py`](../../src/gauntlet_guto/memory/flusher.py), [`lifecycle.py`](../../src/gauntlet_guto/lifecycle.py), linhas 45–130 | **NOVO/ADAPTADO:** checkpoint aceito pode enfileirar memória derivada; falha fica pending. | Enqueue é síncrono; host injeta observer e chama flush assíncrono. Outros event kinds não são autoemitidos; B03/B13. |
| GG36 | Seis jornadas determinísticas J0–J5 | [`tests/e2e`](../../tests/e2e) | **NOVO:** fast lane, definition, solo, adaptive, recovery e degraded memory. | Provam policy/core, não qualidade de um modelo real nem instalação pública do plugin. |
| GG37 | Benchmark de ablação proxy | [`run_benchmarks.py`](../../scripts/run_benchmarks.py) | **NOVO:** três pares × duas variantes = seis runs, uma repetição e oito criterion observations. | `billing_tokens: null`; `agent_turns` é sempre zero; `quality_*` compara invariantes construídas da fixture, não um verifier; não prova economia/qualidade; B02/B07. |
| GG38 | Validator de source/archive | [`validate_package.py`](../../scripts/validate_package.py) | **NOVO:** manifests, hooks, agents, provenance, links, secrets e traversal; inventário metadata-first barra aggregate/member/type/path antes de leitura bounded. | Valida distribuição e reduz risco de archive hostil, não o resultado de uma run em projeto externo. |
| GG39 | Clean-install smoke isolado | [`clean_install_smoke.py`](../../scripts/clean_install_smoke.py) | **NOVO:** snapshot source+wheel, igualdade de release/módulos, plugin/skill explicit-only, wheel offline e ambiente filho allowlisted sem secrets/proxies. | Sem `--require-codex-plugin`, pode usar staged fallback quando a CLI Codex não existe; CI não prova `plugin add` real. |
| GG40 | CI 3.11/3.14 | [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml) | **NOVO:** pytest, validator, benchmark, build/archive e smoke. | O run remoto atual não iniciou por billing da conta, não por falha de teste; B16. |
| GG41 | Deadline/allowance monotônico e prova tardia | [`clock.py`](../../src/gauntlet_guto/clock.py), linhas 12–35; [`loop.py`](../../src/gauntlet_guto/loop.py), linhas 83–227 | **NOVO/ADAPTADO** de Boundary/Marathon. | Callback recebe allowance, mas não é interrompido; persistência cross-process é B17. |
| GG42 | ContextFingerprint, WorkResult e LoopMetrics | [`loop.py`](../../src/gauntlet_guto/loop.py), linhas 21–80 e 140–273 | **NOVO:** fingerprints caller-supplied, drift material e métricas da aresta. | `previous_context`/`changed_from` não governam fluxo; SoloLoop não mede spawn/critic. Não fecha B09. |
| GG43 | No-progress e outcome policy | [`stop.py`](../../src/gauntlet_guto/stop.py), linhas 35–105 | **ADAPTADO** de Gauntlet/Marathon. | Primeiro zero-delta pede alternativa, segundo para; não prova que a string representa estratégia material e não está ligada ao SoloLoop. |
| GG44 | Bridge definition-inbox → run-inbox | [`hook_runtime.py`](../../src/gauntlet_guto/hook_runtime.py), linhas 241–335 e 588–671 | **MIGRADO-C/ADAPTADO** do request anchor Orion. | Receipt deve corresponder ao prefixo durável; attach copia e fecha. A validação automática só ocorre no store repo-local; store custom bypassa o bridge. |
| GG45 | Contratos provider-neutral de memória + NullMemory | [`memory/contracts.py`](../../src/gauntlet_guto/memory/contracts.py), linhas 17–213; [`port.py`](../../src/gauntlet_guto/memory/port.py); [`null.py`](../../src/gauntlet_guto/memory/null.py) | **NOVO:** seis recall statuses, cinco event kinds, provenance e IDs idempotentes. | Só checkpoint tem seam específica; enums não provam wiring dos outros quatro eventos. |
| GG46 | Event log fail-closed por identidade/sequência | [`events.py`](../../src/gauntlet_guto/events.py), linhas 13–102; [`store.py`](../../src/gauntlet_guto/store.py), linhas 299–368 | **MIGRADO-C/ADAPTADO** do ledger Orion. | Relê/reescreve o arquivo inteiro, tem custo acumulado O(n²), usa `fcntl` POSIX e não transaciona junto com state; B26 bloqueia granularidade de B21. |
| GG47 | Limites físicos do specialist capsule | [`agents/capsule.py`](../../src/gauntlet_guto/agents/capsule.py), linhas 12–76 | **NOVO/ADAPTADO:** 16.384 bytes, 64 itens/campo e 1.024 chars/valor. | Limite/sort/dedupe não garantem relevância ou cache hit. |
| GG48 | Contrato MCP Hindsight | [`hindsight_mcp.py`](../../src/gauntlet_guto/memory/transports/hindsight_mcp.py), linhas 29–202 | **NOVO:** initialize, SSE/JSON, session ID, cap 4 MiB e replace. | Não inicia servidor nem implementa auth; loopback é validado no MemoryConfig. |
| GG49 | Outbox/flusher restart-safe | [`outbox.py`](../../src/gauntlet_guto/memory/outbox.py), linhas 45–236; [`flusher.py`](../../src/gauntlet_guto/memory/flusher.py), linhas 30–111 | **NOVO:** WAL, idempotência, `BEGIN IMMEDIATE`, lease/reclaim e flush explícito. | Sem background worker, retry cap ou backoff exponencial; pending pode durar indefinidamente. |
| GG50 | Console entrypoint e zero deps runtime | [`pyproject.toml`](../../pyproject.toml), linhas 5–32; [`__main__.py`](../../src/gauntlet_guto/__main__.py) | **NOVO:** `gauntlet-guto`/`python -m`, Python ≥3.11 e `dependencies = []`. | Wheel não instala plugin/skill. |

### O limite exato da “automação após aprovação”

Há duas interpretações diferentes, e misturá-las produziria um claim falso:

1. **Workflow dentro do Codex:** a skill determina que, depois do hash exato,
   o root continue sem novos gates humanos entre build, verify e critic comum.
   Isso está implementado como contrato operacional em [`SKILL.md`](../../skills/gauntlet-guto/SKILL.md),
   linhas 18–41.
2. **Programa autônomo independente:** não está implementado. A CLI não possui
   comando `run`; `SoloLoop.run()` executa uma aresta e o
   `ExecutionGraphRouter` escolhe a próxima aresta Guto, mas quem invoca a skill
   continua sendo o root. Não há daemon, model SDK, Agents SDK, generic DAG
   runner ou processo que convoque Codex/Claude sozinho.

Portanto, a automação atual é **Codex-hosted e policy-assisted**, não um
orquestrador standalone. Essa escolha evita API paga e respeita a subscription,
mas B21 precisa ser fechado para tornar a continuidade entre arestas realmente
durável e observável sem depender apenas da disciplina do root.

## Guto Skills — feature por feature

Snapshots instalados auditados em 2026-08-13:
`~/.codex/skills/guto-{plan,build,verify,review}/SKILL.md`. O adapter local
detecta exatamente esses quatro nomes; ele não copia nem altera os packages.

### `guto-plan`

| ID | Feature do contrato Guto | Estado no Gauntlet-Guto | Evidência/motivo |
|---|---|---|---|
| GP01 | Planning não modifica produto e para antes de Build | **MIGRADO-C/ADAPTADO** | Gauntlet mantém `DRAFT`, proíbe implementação e para em `PLAN_READY`. |
| GP02 | Child skills vendorizadas, lidas integralmente e `BLOCKED` se ausentes | **NÃO MIGRADO / COMPÕE** | Adapter só detecta a skill externa; quando o root a usa, seu contrato original continua valendo. |
| GP03 | Whitelist exata de seis child skills | **NÃO MIGRADO / COMPÕE** | Core conhece apenas as quatro fases Guto e não replica loaders/whitelist. |
| GP04 | `context-engineering` novo, obrigatório e primeiro | **PARCIAL/COMPÕE** | Definition exige exploração, mas não executa/prova esse child skill. |
| GP05 | Context pack com pedido, docs, código, testes, stack, evidência, gaps e exclusões | **PARCIAL** | Request/contract/capsule cobrem parte; não há artefato tipado com toda a lista e fontes excluídas. |
| GP06 | Routing `USE/REUSE/SKIP/BLOCKED` para interview/idea/clarification/spec/breakdown | **NÃO MIGRADO / COMPÕE** | Fallback nativo não produz essa tabela; `guto-plan` externa continua capaz. |
| GP07 | Âncora original separa pedido de escopo sugerido | **MIGRADO-C** | `request_verbatim`, ledger e hash preservam o estimand. |
| GP08 | Entrevista, refinamento, clarificação e spec apenas quando necessários | **COMPÕE** | O core resolve escolhas materiais, mas não reimplementa os métodos. B05. |
| GP09 | Breakdown dependente antes de `PLAN_READY` | **ADAPTADO** | Usa critérios e WorkPackages on-demand; não exige decomposição completa antecipada. |
| GP10 | Repetir Planning só com informação material nova | **PARCIAL** | No-progress existe para execução, não gate específico da definição. |
| GP11 | Exit decision-complete inclui user, arquitetura, riscos, premissas, tasks e evidência | **PARCIAL** | Objective/criteria/proof/boundaries são tipados; user/arquitetura/risco/assumptions não. |
| GP12 | `tasks/plan.md`, `tasks/todo.md`, `tasks/state.md` e `PLAN_VERSION` | **SUBSTITUÍDO/COMPÕE** | Contract/state/events/inbox/capsule são autoridade; arquivos Guto podem coexistir. |
| GP13 | `PLAN_READY`, `DECISION_REQUIRED`, `BLOCKED` e handoff humano | **ADAPTADO** | Preserva PLAN_READY e fortalece aprovação com SHA-256 exato/DRAFT-ACTIVE. |
| GP14 | Checklist final de coerência e não implementação | **COMPÕE; sem gate Python equivalente** | Parser valida estrutura/hash, não a execução de cada passo metodológico. |

### `guto-build`

| ID | Feature do contrato Guto | Estado no Gauntlet-Guto | Evidência/motivo |
|---|---|---|---|
| GB01 | Executar versão aprovada sem mudar objetivo/escopo/aceite | **MIGRADO-C/ADAPTADO** | SoloLoop exige `ACTIVE` e receipt durável correspondente a `run_id + session_id + contract_hash + contract_version`; `save_state()` não pode criar o receipt. |
| GB02 | Child skills locais, sem substituição lembrada/externa | **NÃO MIGRADO / COMPÕE** | Adapter detecta somente o SKILL superior. |
| GB03 | Ordem fixa context→breakdown→source→incremental | **NÃO MIGRADO como core / COMPÕE** | A sequência externa continua válida quando chamada; não virou Council interno. |
| GB04 | Plan version/checklist/decisão resolvida/worktree inventariado | **PARCIAL/ADAPTADO** | Hash/boundaries são enforced; `tasks/*` e inventário completo não são precondições Python. |
| GB05 | Fresh execution context pack em toda invocação | **PARCIAL/COMPÕE** | Capsule/fingerprint existem, mas não equivalem ao pack completo do Guto Build. |
| GB06 | Task preflight com deps, tamanho, arquivos, testes e estado | **ADAPTADO** | WorkPackage contém goal, acceptance, deps, ownership, risco, duração e probe; sem child obrigatório. |
| GB07 | Source-driven pass obrigatório sempre | **NÃO MIGRADO / COMPÕE** | Native fallback não busca docs automaticamente; skill externa mantém a obrigação. |
| GB08 | Menores slices úteis | **MIGRADO-C/ADAPTADO** | Uma aresta/pacote útil por chamada. |
| GB09 | Só arquivos necessários; preservar trabalho alheio | **MIGRADO como policy; executor aplica** | Skill explicita preservação, mas Python não controla writes do callback. |
| GB10 | Atualizar todo/state só com evidência | **SUBSTITUÍDO** | Evidence/checkpoint/state/capsule por run substituem checkboxes globais. |
| GB11 | Drift material retorna Planning; detalhe reversível não | **MIGRADO-C/ADAPTADO** | Material change bloqueia e reaprova; repair técnico vira hard-gap. |
| GB12 | Nunca iniciar Verify/Review automaticamente | **NÃO MIGRADO — REJEITADO** | Depois de um único hash, Gauntlet cruza work→verify automaticamente. |
| GB13 | Nunca push/merge/deploy automaticamente | **COMPÕE com boundaries** | Core não implementa Git/deploy; irreversível fora do envelope para. |
| GB14 | Status BUILD/REPLAN/PLAN_REQUIRED/BLOCKED | **ADAPTADO** | Usa SATISFIED/PARTIAL/STOPPED e repair/backlog. |
| GB15 | Checklist prova quatro children e local evidence | **COMPÕE; adapter não prova** | Compatibility test cobre descoberta/não mutação, não execução dos children. |

### `guto-verify`

| ID | Feature do contrato Guto | Estado no Gauntlet-Guto | Evidência/motivo |
|---|---|---|---|
| GV01 | Verificação independente/evidence-first, sem silent repair | **PARCIAL/ADAPTADO** | Worker/verifier são interfaces separadas, evidence-first e falha gera repair package; independência real de thread/ator e read-only dependem da composição do host. |
| GV02 | Child skills locais e bloqueio se ausentes | **NÃO MIGRADO / COMPÕE** | Adapter não carrega children. |
| GV03 | Context obrigatório; browser/debug condicionais | **NÃO MIGRADO no core / COMPÕE** | Core modela browser/hard fail, não invoca essas skills. |
| GV04 | Exige plan version, output Build, acceptance/evidence e surfaces | **PARCIAL/ADAPTADO** | Exige contrato ativo/pacote; não exige output formal de Guto Build. |
| GV05 | Context fresco sobre diff/testes/runtime/limites | **PARCIAL/COMPÕE** | Fingerprint/capsule não equivalem à inspeção independente completa. |
| GV06 | Matriz claim→evidence para todo critério | **MIGRADO-C estruturalmente** | Criterion, ProofContract, EvidenceRecord e current acceptance. |
| GV07 | Teste/build/lint/query/API/artifact/browser conforme claim | **MIGRADO-C/ADAPTADO** | Producers e proof procedure representam as surfaces. |
| GV08 | Registrar exit status, output, ambiente e revisão | **PARCIAL** | Record tem invocation/status/artifact/time/revision, não campos próprios de exit/output/environment. |
| GV09 | Browser skill só para browser claim | **COMPÕE/PARCIAL** | Producer.BROWSER existe; routing não chama skill. B04/B11. |
| GV10 | Debug após falha e `FIX_REQUEST` sem editar | **PARCIAL** | Repair package existe; diagnóstico/FIX_REQUEST estruturado não. |
| GV11 | Boundary read-only | **COMPÕE; não sandbox-enforced** | Verifier é callable Python comum. |
| GV12 | VERIFIED só com todos os critérios atuais provados | **MIGRADO-C** | `SATISFIED` exige all-pass da revisão atual. |
| GV13 | Handoff humano antes de Review | **NÃO MIGRADO — REJEITADO** | Review é trigger-based e pode ser pulado em low-risk/hard-green. |
| GV14 | Checklist de freshness/cobertura total | **PARCIAL/ADAPTADO** | Freshness/hard-failure existem; child execution não é provada. |

### `guto-review`

| ID | Feature do contrato Guto | Estado no Gauntlet-Guto | Evidência/motivo |
|---|---|---|---|
| GR01 | Review independente antes de merge | **ADAPTADO/COMPÕE; condicional** | Guto Review entra por trigger; low-risk pode skip. |
| GR02 | Child skills locais e bloqueio se ausentes | **NÃO MIGRADO / COMPÕE** | Adapter não carrega children. |
| GR03 | Context + primary review obrigatórios; specialists condicionais | **NÃO MIGRADO no core / COMPÕE** | Mantidos quando a skill externa roda, não universalizados. |
| GR04 | Verification atual obrigatória; stale retorna REQUIRED | **PARCIAL/ADAPTADO** | Critic carrega revision/refs/hard fails, sem output formal completo de verify. |
| GR05 | Reconstrução ampla de contexto/diff | **NÃO MIGRADO no critic / COMPÕE** | Capsule blind estreita não equivale a context-gap review amplo. |
| GR06 | `CONTEXT_GAP_AUDIT` e replan quando muda contrato | **PARCIAL** | Material change bloqueia; artefato nominal não existe. |
| GR07 | Code review obrigatório multi-eixo | **NÃO MIGRADO como etapa universal / COMPÕE** | Removido para não recriar quality/adversarial obrigatório. |
| GR08 | Finding com severity, location, behavior, remedy e routing | **PARCIAL** | Finding local tem id/criterion/summary/refs; faltam campos restantes. |
| GR09 | Não bloquear por estilo/cleanup alheio | **ADAPTADO como policy** | Critic só cita critério/ref fornecidos. |
| GR10 | Routing explícito simplification/security/performance | **NÃO MIGRADO / COMPÕE** | `MATERIAL_RISK` genérico não substitui três audits especializados. |
| GR11 | Review read-only; fix volta Build→Verify→Review | **MIGRADO-C/ADAPTADO** | Critic read-only; repair volta ao builder/root. |
| GR12 | CRITICAL/REQUIRED/OPTIONAL/NIT/FYI | **NÃO MIGRADO** | Critic usa PASS/FIX/ABSTAIN; B20. |
| GR13 | Routing do finding para Plan/Build/Verify | **PARCIAL** | Material drift e repair existem; finding não carrega destino. |
| GR14 | MERGE_READY/FIX/REPLAN/VERIFY_REQUIRED/BLOCKED | **ADAPTADO** | Critic e run usam status menores/diferentes. |
| GR15 | Merge humano; sem push/deploy | **COMPÕE** | Core não executa essas ações nem adiciona segundo gate universal. |
| GR16 | Checklist prova context audit/review/specialists | **COMPÕE; adapter não prova** | A execução continua responsabilidade da skill externa/root. |

O ganho do Gauntlet-Guto sobre o fluxo Guto puro não é “substituir skills boas”.
É remover os quatro handoffs humanos obrigatórios depois da definição e escolher
por risco/evidência quais capabilities realmente entram. O custo é que o core
precisa de um controller melhor para registrar essa travessia automática; hoje
essa parte ainda reside no root (B21).

## Hindsight — o que foi integrado e o que não foi

Hindsight **não é feature do Orion's Belt canônico nem do Gauntlet original**.
Foi incluído porque o dono usa o MCP e quer reaproveitar aprendizado entre runs.
A integração deliberadamente não transforma memória em autoridade.

| ID | Capability Hindsight | Estado real | Evidência, decisão e limite |
|---|---|---|---|
| HM01 | Desligado por padrão | **IMPLEMENTADO** | [`config.py`](../../src/gauntlet_guto/config.py), linhas 10–18: quando disabled, o core não ganha dependência de memória. |
| HM02 | Porta provider-neutral e baseline no-op | **IMPLEMENTADO** | [`port.py`](../../src/gauntlet_guto/memory/port.py) e [`null.py`](../../src/gauntlet_guto/memory/null.py) separam o contrato do Hindsight concreto. |
| HM03 | Bank separado por identidade de repo | **IMPLEMENTADO** | `gauntlet-guto::<repository_identity>` e a validação do outbox evitam mistura entre projetos. |
| HM04 | Recall contextualizado por repo/run/criterion, com filtro strict entre runs | **IMPLEMENTADO como API opt-in do host** | A query carrega os três IDs, mas retrieval filtra bank/repo + criterion com `all_strict` e deliberadamente pode recuperar aprendizado de outra run. `run_id` isola breaker/proveniência, não o conjunto recuperado; [`contracts.py`](../../src/gauntlet_guto/memory/contracts.py), linhas 66–89, e [`facade.py`](../../src/gauntlet_guto/memory/facade.py), linhas 39–62. |
| HM05 | Hint sempre untrusted/stale, com SHA e evidence refs | **IMPLEMENTADO** | O parser rejeita memória sem proveniência; contract, artifact e evidence atuais continuam sendo autoridade. |
| HM06 | Timeout de até 2 s e breaker após duas falhas | **IMPLEMENTADO** | Timeout/falha vira status e não verdict; o breaker ainda não tem half-open/cooldown automático. |
| HM07 | `max_tokens` como limite conservador de bytes | **PARCIAL, documentado honestamente** | A implementação decrementa bytes UTF-8, não tokens medidos; o nome da opção não deve ser usado como métrica de token. |
| HM08 | Allowlist de cinco eventos derivados | **PARCIAL** | Os tipos e campos permitidos existem, mas o runtime não emite todos automaticamente. |
| HM09 | Enqueue após checkpoint aceito | **IMPLEMENTADO para checkpoint** | Curation whitelist + ID idempotente + SQLite WAL outbox; o observer é injetado pelo host. |
| HM10 | Plan approval, attempt learning, correction e run summary automáticos | **NÃO MIGRADO — BACKLOG** | Os enums existem, mas CLI, SoloLoop e finalize não ligam automaticamente esses quatro eventos ao lifecycle. |
| HM11 | SQLite outbox idempotente, WAL, lease e retry | **IMPLEMENTADO** | [`outbox.py`](../../src/gauntlet_guto/memory/outbox.py), linhas 45–236; estado pending sobrevive a restart. |
| HM12 | Flush fora do hot path | **IMPLEMENTADO como chamada explícita** | Enqueue é síncrono; [`flusher.py`](../../src/gauntlet_guto/memory/flusher.py) é assíncrono, mas não existe worker de background, retry cap ou backoff exponencial. |
| HM13 | Transporte MCP Hindsight local/loopback | **IMPLEMENTADO** | JSON-RPC Streamable HTTP, JSON/SSE e cap de 4 MiB; não inicia processo, modelo ou provider e não implementa auth. |
| HM14 | Recall automático antes de decisão relevante | **NÃO MIGRADO / HOST-COMPOSED** | `MemoryLifecycle.recall()` é API; scheduler, SoloLoop e critic não a chamam. |
| HM15 | Falha de memória nunca altera verdict | **IMPLEMENTADO fail-open** | Recall degradado, observer exception ou retain pendente preservam a mesma assinatura autoritativa do core. |
| HM16 | `reflect`, `deepen`, mental models e auto-seed | **NÃO MIGRADO — BACKLOG B03** | Operações sintéticas são mais lentas e não provaram ganho sobre capsule local. |
| HM17 | Redaction, retention e delete por run | **NÃO MIGRADO — BACKLOG B13** | Requisito de segurança antes de ampliar retenção; a allowlist não redige segredo dentro do texto permitido. |
| HM18 | Hindsight substitui planning, context engineering ou evidence | **NÃO MIGRADO — REJEITADO** | Memória é derivada e não autoritativa; contract, artifact e evidence atual sempre vencem. |
| HM19 | Contenção de path e permissões privadas do outbox | **NÃO MIGRADO — BACKLOG B27** | O SQLite atual segue ancestral symlink e herda umask; Hindsight deve continuar desligado até managed root e modos privados terem regressão equivalente ao RunStore. |

## O que foi deliberadamente deixado de fora — síntese nominal

| Grupo ausente | Decisão | Por que não foi migrado |
|---|---|---|
| Council fixo, 10 estágios e Control Graph universal | **REJEITADO** | Impõe planejamento/review a tarefa simples e multiplica model work/context. |
| Quality + simplification + adversarial sempre | **REJEITADO como default** | São capabilities úteis; entram apenas quando risco, julgamento ou falha material justificam. |
| 24 hooks Orion, Stop/PreTool/PostTool globais | **REJEITADO como conjunto** | Só 3 hooks identity-bound são necessários ao core; globalidade causou falso sequestro entre runs/sessões. |
| Doctors, Hookify, Git hooks, DS/UI/deploy/data rules | **COMPÕEM externamente** | São regras do projeto-alvo, não do algoritmo Gauntlet. Profiles opcionais são B11. |
| Copier brownfield + reconciler de dezenas de arquivos | **SUBSTITUÍDO** | Marketplace/plugin e wheel reduzem a superfície instalada. |
| Knowledge Graph/Understand, Firecrawl corpus e ingest pipeline | **NÃO APLICÁVEL** | O root pode usar providers existentes; o core não mantém corpus/código indexado. |
| Claude/Sonnet/Haiku chamados pelo Codex | **NÃO MIGRADO — B01** | Não há interop nativo aprovado entre subscriptions e não será usada API paga. |
| Model pins/Agents SDK/Responses API | **REJEITADO no core** | Violaria o requisito subscription-first e criaria billing separado. |
| Fixed critic count, second judge, debate e nested agents | **REJEITADO** | Ausência de evidência de breakeven; aumenta tokens/coordenação. |
| Prompt “até perfeito” e round ilimitado | **REJEITADO** | Boundary, all-pass, no-progress e diminishing returns são stops falsificáveis. |
| Blind A/B executor completo | **BACKLOG B19** | Input blind/bounded existe, mas fresh conversation e comparação anônima side-by-side não são garantidas. |
| Ranking tipado do maior gap | **BACKLOG B20** | O scheduler atual escolhe hard/cheap, não impacto/score delta. |
| Controller durável de todas as arestas | **BACKLOG B21** | A política existe, mas root repete package/fanout/critic; não há `run` standalone. |
| Integration/smoothing pass executável | **BACKLOG B22** | Deve ser opcional e acionado por mudança cross-component, não novo gate fixo. |
| Workbench/live progress | **BACKLOG B14** | Falta view read-only derivada do estado, sem segunda autoridade. |
| Hindsight outbox seguro | **BACKLOG B27** | A integração é opt-in; antes de habilitá-la faltam contenção de symlink e DB/WAL/SHM privados. |
| Medição causal de quota/token/custo | **BACKLOG B02/B07/B09** | Proxy determinístico não mede subscription nem isola causalidade. |
| Âncora monotônica de budget entre processos | **BACKLOG B17, baixa prioridade** | O dono retirou isso do critério de release; não justifica ampliar o harness. |

## Por que o Orion ficou caro — o que é prova e o que é inferência

| Afirmação | Veredito | Dado |
|---|---|---|
| O incidente observado durou horas e acumulou contexto enorme | **PROVADO localmente** | 14h08m17s; 258.734.831 tokens cumulativos; 98,0% do input agregado marcado como cacheado. Ver [causa raiz](orions-belt-root-cause.md), M01–M05. |
| Os wrappers shell/Python sozinhos explicam as horas | **REFUTADO como causa suficiente** | A latência direta medida era pequena; o amplificador é o model work induzido pela topologia. |
| Council fixo cria mais chamadas/reentradas | **PROVADO estruturalmente** | Dez estágios, reviewers independentes e reentrada em quality/simplification/adversarial no runtime Orion. |
| Council foi a única causa de zerar a subscription | **NÃO PROVADO** | Não há breakdown causal por fase/modelo/subagent e os traces não são uma fatura. |
| Harness completo pode custar muito mais que solo | **PROVADO em benchmark externo, não no Orion** | Anthropic: US$9/20 min solo versus US$200/6 h planner+builder+evaluator; versão posterior US$124,70, com 91,3% no builder. |
| Multi-agent sempre melhora coding | **REFUTADO como regra universal** | Anthropic reporta ~15× tokens vs chat no sistema de pesquisa e alerta que coding tem menos tarefas independentemente paralelizáveis. |
| Prompt caching resolve contexto ruim | **REFUTADO** | Cache reduz recomputação de prefixo idêntico; não reduz distração, coordenação nem a quantidade de requests. |

A causa raiz mais bem sustentada é, portanto, **topologia fixa multiplicando
trabalho de modelo e contexto**, não “Python lento”, “falta de caching” ou um único
subagent errado. O quanto cada estágio contribuiu só poderá ser respondido pelo
replay controlado B07.

## Drifts e limitações atuais do Gauntlet-Guto

Estes itens impedem que o relatório transforme intenção em claim de paridade:

1. `CriticTrigger.EXPLICIT_REQUIRED` existe, mas não há `critic_required` no
   `RunContract`/schema. Um pedido explícito depende hoje do root construir o
   trigger corretamente (B18).
2. “Blind critic” significa cego à justificativa do builder; não significa A/B
   anônimo, randomizado e side-by-side (B19).
3. `scheduler._priority()` ordena hard gap, tempo e ID; não modela severidade,
   impacto ou expected score delta. Logo GL11/LE08 são parciais (B20).
4. WorkPackages, checkpoints, registry e tentativas são policy objects em
   memória. `RunState` persiste identidade/status, não current package, failed
   approaches, strategy, score delta ou remaining work (B21).
5. `SoloLoop` executa uma aresta; `ExecutionGraphRouter` escolhe
   Build→Verify→Review, reparo bloqueante ou conclusão. A travessia real ainda é
   feita pelo root Codex e a persistência granular continua em B21.
6. Não existe integrator/smoothing executor, apenas responsabilidade textual do
   root (B22).
7. O benchmark não mede tokens, quota, cache hit, qualidade de modelo ou custo
   monetário. `quality_*` é apenas igualdade de uma fixture construída e
   `agent_turns` permanece zero. Nenhuma economia está provada (B02/B07/B09).
8. A GitHub Actions do SHA público não iniciou por billing da conta (B16). Isso
   não torna os testes locais vermelhos, mas impede alegar CI hospedada verde.
9. A âncora de budget entre processos é parcial, porém não bloqueia release por
   decisão explícita do dono (B17).
10. O event log atual é correto para os três eventos de contrato do alpha, mas
    seu rewrite integral cresce O(n²); granularidade de controller depende de
    B26 antes de B21.
11. J0 não é literalmente zero processo: o Codex ignora matcher em
    `UserPromptSubmit`, portanto a captura verbatim exige um command hook local
    síncrono por prompt. O no-op prova zero state/output/network/model/spawn; uma
    amostra local de 30 execuções teve mediana aproximada de 46 ms, sem valor de
    SLA. Remover o processo sem perder captura depende da plataforma (B28).

## Método, provas e limites

- Orion foi lido de um archive Git limpo do SHA
  `4b1ee8a8a6a6c7fb2e5916640bbae191349a3558`, não da working tree mutável.
- As contagens foram derivadas dos registries/diretórios e confrontadas com os
  linters do próprio Orion. O drift 23→24 hooks e 12→14 Hookify é achado do
  código, não estimativa.
- Gauntlet-Guto foi inventariado a partir do source, manifests, testes e docs da
  árvore baseada em `ef08f8678c50a8005525fc4774c3c3717ff1af58`; o estado exato
  auditado é o commit Git que contém este relatório, não a base isolada.
- “Migrado” é equivalência comportamental clean-room. Nenhum arquivo Orion ou
  Guto Skills foi copiado para o core MIT.
- Os testes determinísticos provam decisões da policy. Não provam que um modelo
  futuro obedecerá toda instrução, nem que a subscription consumirá menos quota.
- Fontes comunitárias/implementações novas servem como referências de design,
  não como validação madura do método.

## Fontes e limites de prova

### Fonte primária do método

- [Matt Shumer — How to Run a Gauntlet Loop](https://somethingbig.ai/gauntlet-loop).

### Síntese secundária de loop engineering

- [Prompt Index — AI Loop Engineering: Gauntlet Loop Guide](https://www.thepromptindex.com/ai-loop-engineering-gauntlet-loop-guide.html#three-elements).

### Casos e implementações primárias de si próprias

- [`mshumer/Claude-of-Duty`](https://github.com/mshumer/Claude-of-Duty), snapshot pesquisado `d9b237b75c9304ab8d9ef4cfa0c3568c7c11a853`.
- [`cgraves09/gauntlet`](https://github.com/cgraves09/gauntlet), snapshot pesquisado `0840de7e5e4e82da8eb700a4658f643ea1d66993`.
- [`jjuraszek/pi-gauntlet`](https://github.com/jjuraszek/pi-gauntlet), snapshot pesquisado `a4d4226a721d0856ce107283814b68b20c61720f`.

### Fontes oficiais de engenharia

- [OpenAI — Unrolling the Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop/): crescimento do prompt, compaction e exact-prefix caching.
- [OpenAI — Codex subagents](https://developers.openai.com/codex/subagents): custom agents, thread cost e casos de paralelismo.
- [OpenAI — Harness engineering](https://openai.com/index/harness-engineering/): observabilidade e reviews específicos no harness, não Council universal.
- [OpenAI — Running Codex safely](https://openai.com/index/running-codex-safely/): autonomia rotineira e gates para ações de maior consequência.
- [OpenAI — Hooks, matcher patterns](https://learn.chatgpt.com/docs/hooks#matcher-patterns): `UserPromptSubmit` ignora matcher.
- [OpenAI — Hooks em background](https://learn.chatgpt.com/docs/hooks#run-hooks-in-the-background): command hooks são síncronos por padrão; background entrega contexto depois e não controla a operação que o disparou.
- [Anthropic — Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/engineering/harness-design-long-running-apps): solo versus harness e remoção posterior de evaluator/sprints.
- [Anthropic — How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system): custo de tokens, breadth-first e limites para coding.
- [Anthropic — Demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents): graders determinísticos primeiro e calibração de model graders.
- [Anthropic — Claude Code prompt caching](https://code.claude.com/docs/en/prompt-caching): cache por prefixo/conversa e custo inicial de subagent.
- [Hindsight — Recall vs Reflect](https://hindsight.vectorize.io/blog/2026/07/24/recall-vs-reflect): operação de hot path versus síntese deliberada.

### Fontes locais

- [Auditoria de causa raiz do Orion](orions-belt-root-cause.md).
- [Contrato de arquitetura](../architecture/runtime.md).
- [Backlog explícito](../backlog.md).
- [`PROVENANCE.json`](../../PROVENANCE.json) e [`THIRD_PARTY_LICENSES.md`](../../THIRD_PARTY_LICENSES.md).

Conclusão técnica: o Gauntlet-Guto preserva parte dos invariantes de continuidade
e prova que funcionavam no Orion, mas checkpoints/evidence completos ainda são
in-process e a topologia universal foi rejeitada. Ele adapta os invariantes
centrais do Gauntlet como policy Codex-hosted e diverge deliberadamente do
builder/critic fresco por peça; ainda não é o orquestrador
standalone, A/B evaluator ou largest-gap engine completo que uma leitura ampla
de “tudo automático” poderia sugerir. Esses deltas estão nomeados no backlog,
em vez de serem escondidos por um claim de migração total.
