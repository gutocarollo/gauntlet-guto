# Contrato do runtime adaptativo

Status: **arquitetura aprovada; implementação ainda parcial**. Este documento define o comportamento que os slices posteriores devem provar. Nomes de arquivos e eventos abaixo são contratos-alvo, não evidência de que todos já estejam materializados.

## Norte

Gauntlet-Guto será um control plane local, explícito e Codex-first. Depois de uma única aprovação humana, o root agent poderá trabalhar autonomamente dentro de objetivo, critérios de aceite, fronteira de mutação e orçamento de até 2 horas. A decomposição, o fan-out e a profundidade da verificação serão decisões do scheduler a cada estado; não haverá Council obrigatório nem número fixo de rodadas.

O princípio do Gauntlet preservado é: decompor apenas quando partes independentes puderem ser julgadas separadamente; dar ao builder uma meta verificável; fazer um critic independente inspecionar o artefato real quando julgamento subjetivo ou risco justificar; repetir somente diante de um gap material e uma rota de correção nova. A referência é um comparador, não uma promessa de vitória.

## Autoridade e lifecycle planejado

```text
invocação explícita
      │
      ▼
   DEFINE ──► aprovação humana ──► SCHEDULE
                                     │
                          ┌──────────┼──────────┐
                          ▼          ▼          ▼
                        PROBE      WORK      FINALIZE
                          └──────────┼──────────┘
                                     ▼
                                  VERIFY
                                     │
                              critic condicional
                                     │
                       PASS / PAUSED / BLOCKED / BUDGET
```

Antes da aprovação, DEFINE pode ler, pesquisar e propor. Depois dela, o runtime deve operar dentro do envelope aceito. A ordem de autoridade é:

1. pedido original verbatim;
2. emendas humanas aceitas e versionadas;
3. objetivo, critérios, fronteira e orçamento congelados;
4. estado estruturado do run;
5. views Markdown e resumos de agentes;
6. memória Hindsight, sempre derivada.

Um resultado de modelo nunca altera silenciosamente os quatro primeiros níveis. Mudança material de objetivo, critério, fronteira ou orçamento exige nova aprovação. Drift reversível dentro da fronteira vira amendment versionado e item explícito de backlog.

## Ledger de decisões D1–D24

Esta tabela registra a decisão adotada, não apenas a opção originalmente recomendada na entrevista.

| ID | Decisão adotada | Consequência operacional |
|---|---|---|
| D1 | Core independente com adapter para Guto Skills | O loop não depende de `guto-plan/build/verify/review`; quando instaladas, essas skills entram como capabilities, não como fases obrigatórias. |
| D2 | Codex por subscription; única integração paga por API é o MCP Hindsight já existente | O core não solicita `OPENAI_API_KEY`, não estima dólar por token e não troca a subscription por chamadas próprias. |
| D3 | Contrato provider-neutral, MVP Codex-first; adapter Claude permanece pendente | Toda divergência de paridade deve constar em `docs/backlog.md`, sem simular suporte. |
| D4 | Autonomia ampla depois da aprovação | Dentro do envelope, o agente pode editar, testar, criar commits e escolher a rota; não reabre microaprovações. |
| D5 | Amendments versionados | Drift local, reversível e dentro da fronteira é registrado; mudança material retorna ao humano. |
| D6 | JSON estruturado como autoridade, Markdown como view, pedido verbatim separado | Resumo legível nunca substitui campos canônicos nem reescreve o pedido. |
| D7 | Gates binários para não regressão; score apenas para qualidade subjetiva | Teste, lint, segurança e invariantes não podem ser compensados por nota média. |
| D8 | Orçamento padrão máximo de 2 horas por run | A UI deve dizer “tentativa de melhoria”; expiração entrega estado e evidência, não inventa sucesso. |
| D9 | Política de no-progress por assinatura de falha | Primeira repetição exige rota materialmente diferente; segunda repetição sem delta encerra ou escala. |
| D10 | Escada adaptativa de verificadores | O scheduler começa pela prova mais barata capaz de falsificar o claim e sobe somente por risco ou evidência insuficiente. |
| D11 | Critic híbrido e separado | É dispensado em trabalho determinístico simples e ativado para comparação subjetiva, risco alto ou dúvida residual. |
| D12 | O root escolhe modelos disponíveis no mesmo provider | Uma execução Codex não tenta chamar a subscription Claude; ausência de modelo especializado degrada explicitamente a capability. |
| D13 | Escalação por risco, incerteza e força da evidência | Tamanho do diff isoladamente não decide o esforço. |
| D14 | Usar toda concorrência disponível somente para pacotes realmente independentes | Concern acoplado mantém owner único; paralelismo não é meta em si. |
| D15 | Checkpoint Git por critério aceito | Não haverá commit por tool call; cada checkpoint precisa de prova associada e commits existentes não são apagados. |
| D16 | Prefixo estável pequeno, capsule por papel, deltas e hidratação por hash | Contexto integral não é duplicado em cada agente; artefatos são lidos sob demanda. |
| D17 | Registry multi-run com isolamento | Cada run tem diretório, lock e next action próprios; não há um único `ACTIVE` como autoridade global. |
| D18 | Portar gates úteis como core mínimo, profile, risco ou on-demand | A matriz nominal da auditoria decide cada mecanismo; Council/Stop universal é removido. |
| D19 | Validação empírica da subscription | Medir duração, chamadas, subagents, tokens visíveis e quota exibida; custo por fase em dólares não será fabricado. |
| D20 | Reimplementação clean-room com proveniência do Orion's Belt | Conceitos úteis são adaptados; o harness pesado e conteúdo CC-BY-SA não são copiados para o core MIT. |
| D21 | Repositório público, marcado experimental até jornadas verdes | Publicação não converte contrato em runtime pronto. |
| D22 | Três camadas de memória | Inbox verbatim local, run anchor isolado e Hindsight derivado/recuperável. |
| D23 | Fronteira destrutiva mínima | O agente não apaga commits, working tree nem repositório; operações irreversíveis fora do envelope param. |
| D24 | Ativação somente explícita | Perguntas normais e fixes rápidos continuam fora do Gauntlet. |

## Estado durável alvo

```text
.gauntlet/
├── inbox/                 # prompts verbatim, append-only
├── runs/<run-id>/
│   ├── contract.json      # objetivo, aceite, fronteira, orçamento, versão
│   ├── state.json         # estado canônico, locks, tentativas e next action
│   ├── requests/          # âncora verbatim + amendments
│   ├── work/              # pacotes e ownership
│   ├── findings.jsonl     # findings estáveis, deduplicados por fingerprint
│   ├── evidence/          # manifests e artefatos, não prosa do builder
│   └── events.jsonl       # transição append-only
└── registry.json          # runs, status e locks; reconstruível dos diretórios
```

Writes estruturados usarão temp file, `fsync` e rename atômico. O estado deve ser reconstruível a partir de contract + events; Markdown é somente projeção. Lock inclui PID e identidade verificável do processo; PID reciclado não autoriza takeover.

Eventos mínimos planejados: `run.defined`, `run.approved`, `package.ready`, `agent.assigned`, `attempt.completed`, `finding.opened`, `finding.resolved`, `evidence.recorded`, `run.paused` e `run.finished`.

## Scheduler adaptativo

Para cada estado, o scheduler seguirá esta ordem:

1. encontrar o próximo critério de aceite ainda sem prova;
2. identificar a prova mais barata que pode falsificá-lo;
3. verificar se há pacote independente e ownership não sobreposto;
4. escolher execução inline ou um agent compatível disponível;
5. reutilizar o mesmo thread quando objetivo, papel e pacote forem compatíveis;
6. hidratar somente o capsule do papel, hashes e deltas desde a tentativa anterior;
7. executar uma mutação coerente e guardar o artefato real;
8. rodar o verificador mínimo;
9. abrir finding estável se falhar; na repetição, exigir diagnóstico ou rota diferente;
10. subir de nível somente quando risco, subjetividade ou evidência residual justificar.

Zero agentes delegados é uma escolha correta quando o trabalho é curto ou acoplado. Fan-out só é permitido entre pacotes com arquivos ou responsabilidades nominalmente separados. Um owner sequencial integra mudanças que compartilham o mesmo estado; essa decisão responde ao risco de ondas paralelas corrigirem sintomas incompatíveis.

## Capabilities e papéis

O scheduler escolhe capabilities, não uma sequência de personas:

- **builder:** muta um pacote sob ownership explícito;
- **probe:** faz exploração somente leitura e retorna localizadores;
- **verifier:** executa prova determinística ou inspeciona evidência;
- **critic:** julga artefato real contra referência/critério subjetivo, com contexto independente;
- **integrator:** resolve conflitos entre pacotes acoplados e revalida o todo;
- **advisor:** oferece opção técnica sem adquirir autoridade sobre estado ou aceite.

Cada assignment deve conter objetivo atômico, arquivos/responsabilidade, critério, comandos possíveis, outputs esperados, referências por hash e proibições. “Veja se está bom” não é assignment.

Fresh critic significa independência da justificativa do builder, não criação compulsória de um thread novo. Ele recebe contract, critério, referência, artefato e findings; não recebe o raciocínio defensivo do builder. A próxima rodada pode reutilizar o mesmo critic enquanto a independência material permanecer.

## Escada de verificação

| Nível | Quando basta | Exemplos de prova |
|---|---|---|
| V0 estrutural | arquivo/contrato determinístico | parse, schema, import, grep nominal |
| V1 unitário | função ou regra local | teste focado, property/invariant |
| V2 integração | fronteira entre componentes | teste de fluxo, CLI real, persistência/restart |
| V3 sistema | comportamento executável completo | journey em repo temporário, falha injetada, resume |
| V4 evidência humana/critic | visual, redação ou trade-off subjetivo | screenshot/render/artefato real contra referência |

Um critic não substitui V0–V3. Inversamente, teste verde não prova estética ou clareza. Findings usam fingerprint estável `(critério, local, assinatura da falha)`; reformatar a mesma crítica não cria progresso.

## Contexto e prompt caching

O Codex documenta que cache hits dependem de prefixo exato e que mudanças de ferramentas, modelo, sandbox ou diretório podem invalidá-los. Por isso o runtime manterá instruções estáveis antes de conteúdo variável, cápsulas pequenas por papel e deltas no final. Compactação persiste contract, findings e next action no disco antes de reduzir a conversa.

O incidente Orion registrou alto aproveitamento de cache; portanto esta arquitetura não atribui o custo a uma falha simples de caching. A hipótese a testar é redução de chamadas totais, duplicação de contexto útil e reentradas de verificação. Somente comparação contrafactual controlada pode quantificar esse delta.

## Hindsight

Hindsight será um adapter opcional. `retain` recebe somente fatos derivados e sanitizados depois do checkpoint; `recall` pode sugerir contexto com limite de tokens. `reflect`, `deepen` e mental models ficam fora do hot path até benchmark próprio. A documentação do Hindsight diferencia `recall` sem LLM de `reflect` com loop e chamadas de modelo, portanto tratá-los como custo equivalente seria erro.

Falha, timeout ou bank vazio nunca bloqueia execução, verificação ou conclusão. Contract e evidência local vencem qualquer memória recuperada. Segredos, prompt verbatim e logs brutos não devem ser enviados automaticamente.

## Terminação e orçamento

O loop encerra com um dos estados explícitos:

- `passed`: todos os critérios binários têm evidência suficiente;
- `budget_exhausted`: prazo atingido; entrega gaps e next action;
- `no_progress`: mesma assinatura falhou após uma rota materialmente diferente;
- `blocked`: decisão humana, credencial ou ambiente externo é indispensável;
- `paused`: checkpoint consistente, retomável sem recontar a história.

Uma referência inalcançável orienta melhoria, mas não impede terminação. Não existe “rodar para sempre”: orçamento, no-progress e decisão humana são stop conditions de produto.

## Fontes primárias e limites

- OpenAI, [Unrolling the Codex agent loop](https://openai.com/index/unrolling-the-codex-agent-loop/): prefixo exato, cache, contexto crescente e compactação.
- OpenAI, [Subagents](https://developers.openai.com/codex/subagents): superfície nativa usada pelo MVP Codex-first.
- Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system): valor e custo do fan-out, sizing por complexidade e limites em coding acoplado.
- Anthropic, [Effective harnesses for long-running agents](https://www.anthropic.com/engineering/harness-design-long-running-apps): estado durável, evaluator e custo de orquestração excessiva.
- Hindsight, [recall vs reflect](https://hindsight.vectorize.io/blog/2026/07/24/recall-vs-reflect): retrieval local versus síntese agentic.
- Matt Shumer, [Gauntlet Loop](https://somethingbig.ai/gauntlet-loop): goal, referência concreta, builder/critic e repetição orientada a gap.

Essas fontes suportam decisões de desenho; não provam antecipadamente que Gauntlet-Guto reduzirá duração ou consumo na subscription. Isso depende das jornadas e benchmarks do backlog.
