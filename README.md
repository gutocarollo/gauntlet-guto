# Gauntlet-Guto

Gauntlet-Guto é um workflow Codex-first para executar um plano aprovado até a
evidência, sem transformar toda tarefa em Council ou em uma sequência fixa de
revisores. A ativação é explícita, a aprovação humana fica vinculada ao hash
exato do contrato e, depois dela, o root do Codex conduz o trabalho dentro de
um budget de admissão de 7.200 segundos.

> **Estado:** MVP alpha. A skill, os hooks vinculados à run, o estado durável,
> o scheduler, as políticas de evidência, specialists/critic e a porta opcional
> de memória estão implementados. O executor é o **root do Codex usando a
> assinatura e as ferramentas nativas**. O pacote Python é uma camada local e
> determinística de política, estado e evidência; ele não é um daemon autônomo,
> não chama modelos e não usa OpenAI, Anthropic ou Agents SDK por API.

## O contrato em uma frase

```text
$gauntlet-guto -> MetaPrompt -> METAPROMPT_READY -> agente fresco
               -> plano + uma revisão independente -> aprovar hash
               -> guto-build -> guto-verify -> guto-review
                      ^              bloqueante |   não bloqueante -> backlog
                      +-------------------------+
```

Uma pergunta comum não ativa o workflow nem cria `.gauntlet/`. Depois da
aprovação, não existem gates humanos entre build, verify e review comuns. Uma
nova aprovação só é necessária quando objetivo, critérios, fronteiras ou budget
mudam materialmente, ou quando uma ação irreversível fica fora do contrato.

O policy loop não consegue interromper magicamente um callback arbitrário: ele
entrega apenas o tempo restante a cada executor, revalida o deadline antes da
próxima ação e rejeita evidência tardia. O root/runner que executa o comando é
responsável por aplicar esse valor como timeout real.

## O que muda em relação a um harness fixo

- **Fast lane:** prompt sem `$gauntlet-guto` executa um único command hook local
  no-op, mas não cria estado, não ativa run, não emite contexto e não chama
  rede, modelo, subagent ou critic.
- **Estado local protegido:** em checkout Git, a primeira captura/`start` só
  persiste depois de provar que `.gauntlet/` está ignorado e não rastreado; o
  preflight não edita a política Git do consumidor.
- **Solo primeiro:** um pacote pequeno pode executar no root com zero subagents
  e zero critics.
- **Fan-out provado:** slots livres não bastam; o scheduler só paraleliza
  pacotes com dependências, ownership e estado mutável disjuntos.
- **Critic condicional:** julgamento subjetivo, risco material, evidência em
  conflito, falha persistente ou exigência explícita são os únicos triggers.
- **Verificação antes de opinião:** testes, lint, typecheck, queries e artefatos
  precedem qualquer critic; prosa não converte hard failure em `PASS`.
- **Recuperação isolada:** binding combina repositório, run e sessão. Uma run de
  outro projeto ou sessão é no-op, não um bloqueador global.
- **Memória não autoritativa:** Hindsight é opt-in, limitado e fail-open. O
  contrato, o estado local e a evidência atual continuam canônicos.

## Instalação no Codex

Pré-requisitos: Codex com suporte a plugins e Python 3.11 ou superior no host.
O repositório já contém o marketplace e o manifest do plugin.

```bash
codex plugin marketplace add gutocarollo/gauntlet-guto --ref main
codex plugin add gauntlet-guto@gauntlet-guto
codex plugin list --available --json
```

O primeiro comando registra o marketplace; o segundo instala o plugin. A
[referência oficial do Codex](https://developers.openai.com/codex/cli/reference#codex-plugin-marketplace)
documenta `owner/repo`, `--ref`, listagem e upgrade. Se a skill recém-instalada
não aparecer, reinicie o Codex. No ChatGPT desktop, alterações de marketplace ou
plugin local também exigem reinício para serem recarregadas, conforme a
[documentação oficial de empacotamento](https://developers.openai.com/plugins/build/plugins#add-a-marketplace-from-the-cli).

O plugin inclui hooks de captura e compactação. Instalar ou habilitar um plugin
**não confia automaticamente nesses hooks**: abra `/hooks`, revise a definição e
confie no hash atual. Hooks novos ou alterados ficam inertes até nova revisão,
como especifica a [documentação oficial de hooks](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks).

## Primeiro uso

No repositório onde o trabalho deve acontecer, invoque a skill nominalmente:

```text
$gauntlet-guto implemente <resultado desejado> e prove <critérios observáveis>
```

O fluxo preserva o pedido verbatim e produz três ciclos. Primeiro,
`context-engineering` → `idea-refine` → entrevista/clarificação material geram o
MetaPrompt com Goal e Real Bar e encerram em `METAPROMPT_READY`. O usuário inicia
o segundo ciclo numa identidade fresca, que executa o MetaPrompt, itera
clarificação/breakdown e recebe uma revisão final independente. Só então o
sistema apresenta `PLAN_READY` com o hash exato. Após a aprovação, o root
atravessa de fato `guto-build → guto-verify → guto-review`; apenas achados
`CRITICAL`, `BLOCKING`, `HIGH` ou `REQUIRED` voltam ao Build. Os demais entram
no backlog explícito e não criam outra rodada.

Inspeção local é read-only:

```bash
python3 -m gauntlet_guto --store .gauntlet/runs status <run-id>
python3 -m gauntlet_guto --store .gauntlet/runs list
```

Em uma nova sessão, a retomada precisa ser literal e explícita:

```text
$gauntlet-guto resume <run-id>
```

Uma pausa explícita usa 24 horas por padrão e nunca retoma por expiração:

```bash
gauntlet-guto pause <run-id> --reason "intervalo do dono"
gauntlet-guto resume <run-id>
```

Deadline, falta de progresso, credencial ou decisão material preservam o melhor
estado conhecido e encerram como `PARTIAL` ou `STOPPED`, com capsule/artefatos
para retomada. Budget esgotado não é ampliado silenciosamente.

O inbox preserva a solicitação e as emendas verbatim fora do prompt. Respostas
explícitas `D[n]` — inclusive curtas como `D24 - A.` — são derivadas desse
registro para uma lista compacta de decisões. A capsule reinjeta somente o
objetivo aprovado, critérios, decisões materiais, evidências, gaps, referências e
próxima ação; o texto bruto continua disponível por referência para auditoria.

O [guia de uso](docs/user-guide.md) contém instalação detalhada, formato da
definição, operação, recovery, Hindsight, falhas esperadas e limitações.

## Plugin e wheel são distribuições diferentes

O **plugin** entrega a skill, as referências e os hooks ao Codex. O repositório
também contém TOMLs de specialists para uso project-local, mas custom agents
não são um componente portátil do manifest do plugin. O **wheel Python** entrega
somente a biblioteca/CLI determinística. Instalar o wheel não instala a skill;
instalar o plugin não cria um serviço que chama modelos.

Para desenvolver ou usar a CLI diretamente:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m gauntlet_guto --help
```

O core não tem dependências Python de runtime. `setuptools`, `build` e `pytest`
são usados apenas para build/teste. Consulte [licenças de terceiros](THIRD_PARTY_LICENSES.md).

## Jornadas implementadas

| Jornada | Comportamento observável |
|---|---|
| J0 — fast lane | prompt comum não cria estado nem ativa run; o hook local retorna sem output/model/network/spawn |
| J1 — definition | invocação explícita cria draft; somente o hash atual ativa |
| J2 — solo | root executa e verifica diretamente, sem spawn/critic obrigatório |
| J3 — adaptive | fan-out somente com independência; threads compatíveis podem ser reutilizadas; critic é condicional |
| J4 — recovery | precompact salva capsule com decisões `D[n]` compactas; reinject exige binding exato; nova sessão usa `resume <run-id>` |
| J5 — memory degraded | Hindsight ausente, lento ou falho não altera o resultado do core |

O perfil de conhecimento adiciona a skill `repo-wiki-curator` quando o usuário
pede curadoria ou o repositório já possui sinais de wiki/indexação. Ele preserva
o melhor do Orion sem transformar wiki lint em gate universal de toda execução.

O processo local de `UserPromptSubmit` é inevitável enquanto a captura verbatim
for preservada: o Codex atual ignora `matcher` nesse evento. Em uma amostra local
desta auditoria, 30 execuções ficaram em aproximadamente 46 ms de mediana; isso
é diagnóstico daquele checkout/máquina, não SLA nem threshold de CI. Consulte a
[documentação oficial de hooks](https://learn.chatgpt.com/docs/hooks#matcher-patterns)
e B28 no [backlog](docs/backlog.md).

## Evidência e benchmark

```bash
python3 -m pytest -q
python3 scripts/run_benchmarks.py --suite smoke
python3 scripts/validate_package.py
python3 -m build
```

O benchmark smoke mede apenas proxies observáveis do core determinístico:
wall-time local, chamadas da policy, agent turns — sempre zero nesta suite —,
spawns/resumes registrados, largura/profundidade, bytes de contexto, delta de
critérios e stop reason. As assinaturas chamadas `quality_*` são invariantes de
uma fixture estrutural construída; nenhum verifier ou modelo mede qualidade
nesse benchmark. Ele faz zero model calls e zero network calls e grava
`billing_tokens: null`. Portanto, não prova economia de tokens, quota, dinheiro,
qualidade ou superioridade do produto. Essas conclusões dependem do piloto real
descrito no [backlog](docs/backlog.md).

## Documentação auditável

- [Guia de uso](docs/user-guide.md): instalação, operação, recovery e falhas.
- [Causa raiz do Orion's Belt](docs/audit/orions-belt-root-cause.md): medições,
  limites causais e decisão nominal dos mecanismos auditados.
- [Matriz Orion × Gauntlet × Guto](docs/audit/orions-gauntlet-migration-matrix.md):
  inventário de hooks, gates, harness, Council, skills, Hindsight e cada decisão
  de migração, adaptação, rejeição ou backlog.
- [Contrato do runtime](docs/architecture/runtime.md): autoridades, lifecycle,
  scheduler adaptativo e ledger D1–D24.
- [Backlog explícito](docs/backlog.md): Claude por subscription, telemetria de
  quota, replay contrafactual, segurança de memória e piloto.
- [Proveniência](PROVENANCE.json): snapshots inspecionados e decisão clean-room.
- [Plano aprovado](tasks/plan.md): jornadas, acceptance criteria e comandos de
  prova do MVP.

## Limitações do MVP

- Codex-first; não existe adapter Claude executável nem chamada Claude por API.
- Hindsight vem desligado e sua habilitação atual é uma API Python para o host,
  não um toggle de CLI.
- Não há medição nativa da quota/billing da assinatura.
- Não há dashboard, daemon, engine genérica de DAG, Council obrigatório,
  segundo judge ou número fixo de rodadas.
- Reattach de uma thread de subagent entre sessões depende da capability do
  runtime; o fallback é thread nova com capsule curta.
- O projeto é alpha e precisa do piloto estratificado antes que limiares de
  adoção ou claims de eficiência sejam tratados como resultado.

## Fontes de projeto

O desenho compara a proposta original de [Gauntlet Loop](https://somethingbig.ai/gauntlet-loop),
a leitura complementar do [Prompt Index](https://www.thepromptindex.com/ai-loop-engineering-gauntlet-loop-guide.html#three-elements),
o [agent loop e prompt caching do Codex](https://openai.com/index/unrolling-the-codex-agent-loop/),
a documentação oficial de [subagents do Codex](https://developers.openai.com/codex/subagents),
os relatos da Anthropic sobre [harnesses longos](https://www.anthropic.com/engineering/harness-design-long-running-apps),
[multi-agent research](https://www.anthropic.com/engineering/multi-agent-research-system)
e [agent evals](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents),
e a distinção Hindsight entre [recall e reflect](https://hindsight.vectorize.io/blog/2026/07/24/recall-vs-reflect).

Licença: MIT. Runtime alvo: Python 3.11+.
