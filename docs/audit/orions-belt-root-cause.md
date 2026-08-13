# Auditoria de causa raiz do Orion's Belt

Snapshot auditado: Orion's Belt `4b1ee8a8a6a6c7fb2e5916640bbae191349a3558`; materialização operacional comparada: Tengwar `.codex/hooks.json` em 2026-08-13. Esta auditoria separa fato observado, inferência causal e hipótese ainda sem contrafactual.

## Veredito

O Orion's Belt não fracassou por falta de mecanismos úteis. Ele preservava o pedido original, mantinha next action atravessando compactação, impedia claims sem evidência e cobria higiene Git/processo. O problema arquitetural foi transformar salvaguardas que deveriam ser condicionais em topologia universal: o `council-gate` obrigava a transição por planejamento de fase/item, slice, validação, commit, quality, simplificação, adversarial e delivery; revisores diferentes tinham reentradas próprias; hooks de Stop e SessionStart tornavam a experiência global mesmo para tarefas que não justificavam Council.

A medição local mostra que wrappers determinísticos contribuíam poucos segundos de latência direta por ciclo, enquanto as fontes oficiais mostram que o custo dominante de harnesses e multi-agent vem do trabalho de modelo que a orquestração induz. Portanto, a explicação mais forte é **multiplicação de chamadas e contexto por topologia fixa**, agravada por verificações sequenciais e reentradas. A participação causal exata de cada componente permanece desconhecida porque não existe replay A/B do mesmo trabalho com e sem Council.

O registro também refuta uma explicação simples baseada em falta de caching: o incidente teve alto input cacheado. Cache eficiente reduz a computação por prefixo repetido; ele não torna gratuita uma quantidade excessiva de chamadas, nem prova que o conteúdo injetado era mínimo ou útil.

## Método e regras de prova

- **provado:** há artefato local/linha, medição reproduzida ou afirmação numérica na fonte primária indicada;
- **inferido:** múltiplas evidências suportam a explicação, mas falta isolamento causal;
- **não provado:** não há dado capaz de sustentar o claim ou seu contrafactual.

Uma fonte que prova adjacência não prova causalidade. Os traces mostram duração/tokens; o código mostra topologia; a combinação sustenta uma hipótese forte, mas não estabelece causalidade quantitativa por fase. A comparação futura precisa manter tarefa, checkout, modelo disponível, fronteira e critérios constantes.

## Registro quantitativo

Todos os números normativos desta auditoria ficam neste registro. Referências Mxx na prosa ou na matriz abaixo herdam rótulo, fonte, localizador e caveat desta linha.

<!-- quantitative-evidence:start -->
| ID | Claim | Valor | Rótulo | Fonte | Localizador | Caveat |
|---|---|---:|---|---|---|---|
| M01 | Janela principal do incidente Orion | 14h08m17s | provado | `trace local consolidado` | `tasks/plan.md:35` | O trace bruto permanece no storage local da sessão e não foi copiado para este repositório. |
| M02 | Janela total do incidente Orion | 20h32m35s | provado | `trace local consolidado` | `tasks/plan.md:35` | Duração inclui espera e ferramentas; não equivale a tempo contínuo de inferência. |
| M03 | Tokens cumulativos no incidente | 258.734.831 | provado | `trace local consolidado` | `tasks/plan.md:35` | Contagem cumulativa deduplicada pela metodologia da exploração; não é fatura em dólares. |
| M04 | Input cacheado no incidente | 252.902.656 / 258.006.821 = 98,0% | provado | `trace local consolidado` | `tasks/plan.md:35` | Percentual agregado não revela utilidade do contexto nem custo por subagent. |
| M05 | Maior quota visível nos traces | 69% | provado | `trace local consolidado` | `tasks/plan.md:35` | Não havia export oficial do dashboard mostrando a trajetória completa da subscription. |
| M06 | Registro materializado do Tengwar | 23 registros / 21 mecanismos lógicos | provado | `.codex/hooks.json` | `/Users/augustocarollo/Developer/tengwar/.codex/hooks.json:3-208` | Council aparece em eventos diferentes, mas é um mecanismo lógico. |
| M07 | Latência direta no-op dos hooks | SessionStart 1,86 s; prompt 0,32 s; Stop 1,23 s | provado | `benchmark shell local` | `tasks/plan.md:36` | Uma amostra no checkout local, com Hindsight excluído; não é p95. |
| M08 | Soma direta dos três agregados no-op | 3,41 s | inferido | `derivação de M07` | `M07: 1,86 + 0,32 + 1,23` | Só representa um ciclo sintético; a frequência real varia por sessão. |
| M09 | Anthropic harness solo versus completo | 20 min / US$ 9 versus 6 h / US$ 200 | provado | [Anthropic harness](https://www.anthropic.com/engineering/harness-design-long-running-apps) | Seção “Evaluation results” | Caso de benchmark da Anthropic; não é Codex subscription nem Orion. |
| M10 | Overhead do harness completo sobre solo | mais de 20× | provado | [Anthropic harness](https://www.anthropic.com/engineering/harness-design-long-running-apps) | Seção “Evaluation results” | Razão de custo daquele experimento; não transfere automaticamente ao projeto. |
| M11 | Consumo multi-agent relativo a chat | cerca de 15× tokens | provado | [Anthropic multi-agent](https://www.anthropic.com/engineering/multi-agent-research-system) | Seção “Performance” | Dado de research; a própria fonte diz que coding tem menos paralelismo útil. |
| M12 | Variância de performance explicada por tokens no BrowseComp | 80% | provado | [Anthropic multi-agent](https://www.anthropic.com/engineering/multi-agent-research-system) | Seção “Performance” | Correlação no eval de pesquisa, não causalidade universal em engenharia. |
| M13 | Paralelismo de pesquisa em cenário complexo | até 90% menos tempo | provado | [Anthropic multi-agent](https://www.anthropic.com/engineering/multi-agent-research-system) | Item “Parallel tool calling” | “Até” e domínio de pesquisa; não justifica fan-out para concern acoplado. |
| M14 | Análise local Claude-of-Duty | ondas +0,46 e defeitos 60→47→66; owner +1,00 e 66→26 | provado | `análise do artefato público` | `tasks/plan.md:39` | Um projeto visual e uma decomposição observada; não é benchmark geral. |
| M15 | Hindsight local observado | 32 ferramentas; 0 banks; retain p95 2,56 s; reflect falho 25 s; deepen 49m43s | provado | `MCP Hindsight local` | `tasks/plan.md:40` | Snapshot de um serviço local; deepen foi uma observação extrema, não distribuição. |
| M16 | Quota atribuível exclusivamente ao Council | 100% | não provado | `ausência de telemetria causal` | `tasks/plan.md:35-36` | Não existe breakdown oficial por fase, modelo, hook ou subagent. |
| M17 | Participação do grafo fixo no custo total | maior que 0%, fração desconhecida | inferido | `código Orion + M03 + M09-M12` | `council_runtime.py:175-267` | A direção é plausível; o tamanho do efeito precisa de replay controlado. |
| M18 | Ganho do Gauntlet-Guto sobre Orion | 0 runs A/B controladas | não provado | `backlog de benchmark` | `docs/backlog.md:B07` | Arquitetura proposta não é evidência de melhoria realizada. |
<!-- quantitative-evidence:end -->

## Reconstrução causal

### O que o código obriga

O runtime do Council define uma cadeia fixa em `/Users/augustocarollo/Developer/orions-belt/templates/.harness/lib/council_runtime.py:22-33`. Depois, planejamento de toda fase/item ocorre em `:175-197`, slice em `:198-200`, validação em `:201-212`, commit em `:213-221`, quality com reviewer independente/reentrada em `:222-238`, simplificação com reentrada em `:239-244`, adversarial com outro reviewer/reentrada em `:245-261` e delivery condicionado às famílias anteriores em `:262-267`.

O gate não é apenas documentação: `/Users/augustocarollo/Developer/orions-belt/templates/.harness/hooks/council-gate.py:19-36` reconstrói eventos, `:53-56` pode bloquear mutações fora do próximo estado e `:61-76` barra Stop/reescreve `required-next`. Na materialização Tengwar, o mesmo mecanismo está registrado em PreToolUse, PostToolUse e Stop (M06).

Assim, uma tarefa simples que entrava no Council adquiria trabalho de planejamento, validação e revisores mesmo quando um teste focado já poderia falsificar o único claim. A latência local do Python/shell não explica horas; o trabalho de LLM que essa máquina de estados exige é o amplificador provável (M07 versus M09-M12).

### Onde a hipótese original acertou

1. **Verificadores sequenciais e reentradas:** provado no runtime do Council.
2. **Council aplicado com granularidade inadequada:** provado como possibilidade estrutural; a frequência histórica por classe de tarefa não foi instrumentada.
3. **Fan-out ruim em concerns acoplados:** sustentado por M14 e pela ressalva oficial da Anthropic de que coding oferece menos subtarefas verdadeiramente paralelas.
4. **Recriar contexto custa capacidade:** sustentado pelas fontes OpenAI/Anthropic; o tamanho efetivo do capsule antigo por subagent não foi medido.
5. **Reutilizar threads compatíveis pode reduzir reidratação:** decisão razoável, ainda sem delta medido no Orion.

### Onde a hipótese precisa ser corrigida

1. **Caching:** M04 mostra que o incidente aproveitou cache em larga escala. O alvo correto é volume total e estabilidade/necessidade do contexto, não uma explicação por falta de cache.
2. **Subagents/modelos:** não há prova de que escolher Luna, Terra, Sonnet ou Haiku de outra forma resolveria o problema. Em subscription, o runtime só pode escolher modelos disponíveis no mesmo provider; modelo diferente também pode romper prefixo exato segundo a OpenAI.
3. **Council como causa única da quota:** M16 é não provado. Ferramentas, duração, compactações, trabalho útil, fan-out e outras sessões são confundidores.
4. **Gauntlet como cura automática:** M18 é não provado. O prompt original incentiva loops longos e critics frescos; sem orçamento/no-progress/adaptação, ele pode repetir o mesmo padrão caro.

## Matriz nominal dos mecanismos reais

“Custo local” referencia M07 quando não há medição isolada confiável. “Trabalho LLM” distingue o hook determinístico do trabalho que sua mensagem pode exigir. As recomendações são para Gauntlet-Guto, não mudanças retroativas no Tengwar.

| ID | Mecanismo | Trigger materializado | Falha real evitada | Custo local / trabalho LLM induzido | Rigidez ou falso positivo | Decisão Gauntlet-Guto | Fonte/localizador |
|---|---|---|---|---|---|---|---|
| G01 | `dev-doctor` | SessionStart | Processos/serviços esquecidos e diagnóstico de stack | Parte de M07; só diagnóstico local | Ruído em repo sem stack e em toda sessão | **perfil/on-demand:** capability declarada pelo projeto | `.codex/hooks.json:8`; `.harness/hooks/dev-doctor.sh` |
| G02 | `marathon-reinject` | SessionStart | Perda de objetivo e next action após compactação/sessão | Parte de M07; contexto curto induz continuidade útil | Um `ACTIVE` global conflita com multi-run | **adaptar:** reinjetar apenas run selecionado pelo registry | `.codex/hooks.json:17`; `.harness/hooks/marathon-reinject.sh` |
| G03 | `git-doctor` | SessionStart | Hooks Git inertes, checkout estranho e risco de entrega errada | Parte de M07; aviso pode exigir investigação | Rodar sempre em tarefa read-only é excesso | **adaptar:** probe inicial e antes de checkpoint Git | `.codex/hooks.json:26`; `.harness/hooks/git-doctor.sh` |
| G04 | `lessons-inject` | SessionStart | Repetição de correções já aprendidas | Parte de M07; injeta texto em todo contexto | Crescimento global e lições irrelevantes | **adaptar:** retrieval por domínio, teto e hash/delta | `.codex/hooks.json:35`; `.harness/hooks/lessons-inject.sh` |
| G05 | `harness-freshness` | SessionStart | Drift entre template e render instalado | Parte de M07; pode gerar tarefa de atualização | Irrelevante no hot path de execução | **on-demand:** install/update/doctor profile | `.codex/hooks.json:44`; `.harness/hooks/harness-freshness.sh` |
| G06 | `harness-block-guard` | SessionStart | Edição acidental de bloco gerado | Parte de M07; normalmente sem LLM | Pode bloquear customização legítima fora de install | **adaptar:** ownership de arquivo no core, guard só em render gerado | `.codex/hooks.json:53`; `.harness/hooks/harness-block-guard.py` |
| G07 | `request-reinject` | SessionStart | Deriva do estimand por compactação | Parte de M07; contexto útil, mas repetido | Reinject integral pode duplicar prompt longo | **preservar/adaptar:** verbatim no disco, capsule + hash no prompt | `.codex/hooks.json:62`; `.harness/hooks/request-reinject.py` |
| G08 | `lei-zero-kickoff` | UserPromptSubmit | Implementação sem procurar reuso | Parte de M07; pode induzir pesquisa ampla | Universaliza discovery mesmo em fix trivial | **perfil:** só tarefa não trivial/feature e uma vez por run | `.codex/hooks.json:73`; `.harness/hooks/lei-zero-kickoff.py` |
| G09 | `request-ledger` | UserPromptSubmit | Perda do pedido original e emendas | Parte de M07; write local, sem model call próprio | Captura prompts alheios se ativação não for explícita | **preservar/adaptar:** inbox global e vínculo ao run apenas após invoke | `.codex/hooks.json:82`; `.harness/hooks/request-ledger.py` |
| G10 | `exploration-kickoff` | UserPromptSubmit | Opinião/plano sem ler docs e código | Parte de M07; induz exploração | Sequência universal pode superar risco real | **adaptar:** probe mínimo por risco/capability | `.codex/hooks.json:91`; `.harness/hooks/exploration-kickoff.py` |
| G11 | `council-gate` | PreToolUse, PostToolUse e Stop | Saltar etapas do Council e self-review | Wrapper em M07; indução de LLM alta por topologia fixa (M17) | É a principal fonte de engessamento; tarefa simples herda grafo inteiro | **rejeitar no hot path:** substituir por scheduler adaptativo; Council vira profile opt-in | `.codex/hooks.json:103,125,178`; `council-gate.py:19-76` |
| G12 | `subagent-throttle` | PreToolUse de spawn | Fan-out ilimitado e exaustão de slots | Parte de M07; evita trabalho LLM excedente | Cap fixo ignora independência e capacidade corrente | **preservar/adaptar:** slots + ownership + independência | `.codex/hooks.json:113`; `.harness/hooks/subagent-throttle.sh` |
| G13 | `ds-gate-posttool` | PostToolUse de escrita | Regressão de tokens/contraste/design system | Só roda guards locais; falha induz correção | Falso positivo fora de UI ou projeto sem DS | **perfil de domínio:** capability opt-in | `.codex/hooks.json:135`; `.harness/hooks/ds-gate-posttool.sh` |
| G14 | `deliverable-scrub-gate` | PostToolUse de escrita | Segredo/termo proibido em deliverable | Parte de M07; correção só quando acha violação | Banlist ampla pode atingir texto legítimo | **perfil/política do repo:** default só segredo de alta confiança | `.codex/hooks.json:145`; `.harness/hooks/deliverable-scrub-gate.sh` |
| G15 | `subagent-release` | SubagentStop | Slot vazado após término | Baixo, local; reduz deadlock | Pode liberar owner errado sem identidade forte | **preservar/adaptar:** lease por run/agent com compare-and-release | `.codex/hooks.json:156`; `.harness/hooks/subagent-release.sh` |
| G16 | `marathon-precompact` | PreCompact | Compactar sem persistir next action | Baixo; evita reconstrução LLM | Só cobre formato Marathon e run global | **preservar/adaptar:** checkpoint atômico do run selecionado | `.codex/hooks.json:167`; `.harness/hooks/marathon-precompact.sh` |
| G17 | `completion-gate` | Stop | Claim de conclusão sem prova | Parte de M07; pode induzir execução de provas | Léxico de claim pode bloquear resposta honesta/read-only | **adaptar:** finalização do run e claims explícitos, não todo Stop | `.codex/hooks.json:183`; `.harness/hooks/completion-gate.py` |
| G18 | `clarification-stop-gate` | Stop | Pergunta de decisão sem trade-offs/evidência | Parte de M07; pode induzir relatório grande | Detecta linguagem ambígua e penaliza dúvida não material | **adaptar:** somente decisão humana material identificada pelo scheduler | `.codex/hooks.json:188`; `.harness/hooks/clarification-stop-gate.py` |
| G19 | `marathon-stop-gate` | Stop | Encerrar execução longa com checklist aberto | Parte de M07; força nova rodada de trabalho | Bloqueia Stop mesmo quando orçamento/no-progress deveria vencer | **adaptar:** só run ativo; respeitar budget, paused, blocked e no-progress | `.codex/hooks.json:193`; `.harness/hooks/marathon-stop-gate.sh` |
| G20 | `reap-leaks` | Stop | Chromium/processos órfãos | Parte de M07; nenhuma chamada de modelo | Reap global pode atingir processo não pertencente ao run | **adaptar:** registry de PID/identidade e reap on-demand/owned | `.codex/hooks.json:198`; `.harness/hooks/reap-leaks.sh` |
| G21 | `capture_stop.py` | Stop | Perder aprendizagem derivada no Hindsight | Fora de M07; M15 mostra caminho potencialmente caro | Rede/memória no Stop pode atrasar ou falhar a conclusão | **rejeitar síncrono:** enqueue fail-open pós-checkpoint; recall sob demanda | `.codex/hooks.json:203`; `.harness/memory/capture_stop.py` |

### Registros versus mecanismos

M06 consolida os registros por comportamento lógico: `council-gate` aparece em múltiplas fases, mas é uma única máquina de estados. `ui-evidence-gate` existe em template/contrato condicional e não apareceu na materialização Codex auditada; por honestidade ele é drift de backlog, não o vigésimo segundo mecanismo ativo. `clarification-plan-gate` também possui superfície Claude condicional, mas o registro Codex observado contém somente `clarification-stop-gate`.

## O que deve ser portado

- **Portar como invariantes:** pedido verbatim, next action durável, evidência antes de claim, locks/leases identificáveis e checkpoint antes de compactação.
- **Adaptar para política dinâmica:** exploração, clarificação, completion, lessons, throttle, Git/dev doctors, DS/UI e scrub.
- **Rejeitar como default:** Council obrigatório, Stop universal que não respeita budget/no-progress e captura Hindsight síncrona.
- **Manter disponível como profile:** Council completo para uma tarefa que prove risco/valor compatível com esse custo.

## Lacunas de prova

1. Não há breakdown oficial da subscription por hook, fase, agent ou modelo; M16 permanece não provado.
2. A amostra de hook é no-op única; falta distribuição por checkout e cold/warm start.
3. O trace bruto do incidente e o output bruto do benchmark local não estão versionados neste repositório; os localizadores apontam para a consolidação aprovada.
4. Não há contrafactual do mesmo task/commit/model executado em Orion, Guto Skills e Gauntlet-Guto.
5. O benefício de thread reuse, capsules e Hindsight recall ainda é hipótese de implementação.

Essas lacunas impedem atribuir percentuais de economia ou declarar superioridade operacional. Elas não impedem remover a obrigatoriedade estrutural já provada no código.
