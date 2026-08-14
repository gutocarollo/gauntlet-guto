# Guia de uso do Gauntlet-Guto

Este guia descreve o MVP `0.1.0` como ele existe. O root do Codex executa o
trabalho com a assinatura e as ferramentas nativas; o Python mantém contratos,
estado, políticas e evidências determinísticas. Não existe model router por API,
worker daemon ou comando único que execute um modelo fora do Codex.

## 1. Modelo operacional

Gauntlet-Guto tem duas superfícies complementares:

1. **Plugin Codex:** contém a skill explicit-only, referências de execução e
   hooks run-scoped. É a superfície portátil que conduz uma tarefa real. O
   checkout também oferece TOMLs project-local para `scout`, `advisor`,
   `builder` e `critic`; eles não fazem parte do manifest portátil do plugin.
2. **Pacote Python:** contém contratos hashados, store, scheduler, evidence
   checkpoint, deadline/no-progress, registry de threads, critic policy,
   recovery e a porta opcional de memória. Essas funções não chamam modelos.

O fluxo normal é:

```text
prompt explícito
  -> idea-refine <-> interview-me/clarification-plan
  -> METAPROMPT_READY -> agente fresco
  -> clarification-plan <-> planning-and-task-breakdown -> 1 plan review
  -> DRAFT com objective + criteria + proof contracts + boundaries
  -> PLAN_READY e aprovação humana do hash exato
  -> ACTIVE e binding da sessão
  -> guto-build -> guto-verify -> guto-review
          ^          bloqueante |   não bloqueante -> backlog
          +---------------------+
  -> SATISFIED | PARTIAL | STOPPED
```

O usuário encerra o primeiro ciclo no MetaPrompt e inicia o segundo em outro
agente. O segundo termina em `PLAN_READY`; a aprovação daquele hash é o último
gate antes da execução. No terceiro ciclo, o root invoca a próxima Guto Skill em
vez de apenas sugeri-la. Não há parada entre Build, Verify e Review comuns. O
root volta a `PLAN_READY` somente quando precisa mudar materialmente o contrato.

## 2. Instalar o plugin

### 2.1 Pré-requisitos

- Codex CLI/desktop com suporte a plugins;
- login por ChatGPT subscription já funcional no Codex;
- Python 3.11 ou superior disponível como `python3` para os hooks;
- Git quando a origem for o repositório remoto.

O projeto não exige `OPENAI_API_KEY` nem `ANTHROPIC_API_KEY`. O Hindsight é a
única integração de rede opcional e usa um MCP loopback já existente.

### 2.2 Registrar o marketplace e instalar

```bash
codex plugin marketplace add gutocarollo/gauntlet-guto --ref main
codex plugin add gauntlet-guto@gauntlet-guto
```

`marketplace add` registra e materializa a fonte Git; ele não substitui
`plugin add`. O nome do marketplace e o nome do plugin são ambos
`gauntlet-guto`, conforme `.agents/plugins/marketplace.json`.

Confira o resultado:

```bash
codex plugin marketplace list --json
codex plugin list --available --json
```

Para atualizar a cópia do marketplace:

```bash
codex plugin marketplace upgrade gauntlet-guto
```

A sintaxe `owner/repo`, o pin `--ref` e os comandos de list/upgrade constam na
[referência oficial do Codex](https://developers.openai.com/codex/cli/reference#codex-plugin-marketplace).

### 2.3 Reinício e confiança nos hooks

Se a skill não aparecer depois da instalação ou de um update, reinicie o Codex.
No ChatGPT desktop, a documentação oficial também manda reiniciar o aplicativo
depois de instalar ou alterar plugins locais. Consulte
[Package your plugin](https://developers.openai.com/plugins/build/plugins#add-a-marketplace-from-the-cli).

O plugin empacota `UserPromptSubmit`, `PreCompact` e `SessionStart`. Eles não
recebem confiança automática:

1. abra `/hooks` no Codex;
2. localize os hooks do plugin `gauntlet-guto`;
3. revise os comandos e eventos;
4. confie no hash atual.

Se o conteúdo do hook mudar, o Codex invalida a confiança anterior e o ignora
até nova revisão. Esse é o comportamento oficial documentado em
[Review and trust hooks](https://learn.chatgpt.com/docs/hooks#review-and-trust-hooks).
Não use `--dangerously-bypass-hook-trust` como configuração cotidiana.

## 3. Plugin versus wheel Python

Instalar o plugin entrega ao Codex:

- `skills/gauntlet-guto/SKILL.md` e suas referências;
- os hooks do lifecycle;
- metadata explicit-only (`allow_implicit_invocation: false`);
- os contratos portáteis de roteamento e critic descritos pela skill.

O checkout do repositório contém adicionalmente `.codex/agents/*.toml` como
configuração project-local. A instalação do plugin não deve ser apresentada
como se registrasse esses custom agents em todo workspace.

Instalar o wheel entrega:

- `gauntlet_guto` como biblioteca Python;
- `python3 -m gauntlet_guto` como CLI determinística.

Uma instalação não substitui a outra. O wheel não registra a skill, e o plugin
não cria um servidor de modelos. Para desenvolvimento local:

```bash
git clone https://github.com/gutocarollo/gauntlet-guto.git
cd gauntlet-guto
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m gauntlet_guto --help
```

## 4. Iniciar uma run

### 4.1 Ativação explícita

O prompt precisa mencionar a skill:

```text
$gauntlet-guto implemente a mudança X, preserve Y e prove Z com o comando W.
```

Qualquer prompt que não começa com `$gauntlet-guto` permanece no fluxo normal.
Não há convite heurístico, autoativação por complexidade nem `ACTIVE` global.
O Codex ainda inicia o command hook local de `UserPromptSubmit` para poder
inspecionar o texto: esse evento não suporta `matcher` por conteúdo. Para prompt
comum o processo retorna vazio, sem estado, contexto, rede, modelo, subagent ou
critic. Remover esse processo também removeria a captura verbatim determinística
da primeira invocação explícita. Veja a
[tabela oficial de matchers](https://learn.chatgpt.com/docs/hooks#matcher-patterns).

Na primeira invocação, o hook abre uma janela explícita e captura o prompt
verbatim em um inbox de definição vinculado ao repositório e à sessão, mas não
cria uma run sozinho. Emendas feitas antes de `start` entram nesse mesmo inbox;
`start` verifica o receipt hashado, copia o prefixo íntegro e fecha a janela.
Uma falha de captura não interrompe o prompt, mas impede que esse fluxo hookado
seja apresentado depois como anchor observado. O root explora o contexto e
produz uma definição JSON com esta forma exata:

```json
{
  "objective": "Um resultado concreto",
  "criteria": [
    {
      "id": "criterion-1",
      "statement": "Comportamento observável",
      "proof_contract": {
        "proof_type": "command",
        "procedure": "comando ou inspeção exata",
        "success_condition": "resultado de sucesso inequívoco"
      }
    }
  ],
  "boundaries": {
    "in_scope": ["alvos autorizados"],
    "out_of_scope": ["exclusões"],
    "constraints": ["não apagar commits nem trabalho existente"]
  }
}
```

Os identificadores de run, sessão e critério aceitam letras, números, ponto,
underscore e hífen, até 128 caracteres, começando por letra ou número.

### 4.2 O que o root persiste

Internamente, o root usa a CLI local equivalente a:

```bash
python3 -m gauntlet_guto --store .gauntlet/runs start \
  --run-id <run-id> \
  --session-id <session-id-real-do-codex> \
  --request-file <pedido-verbatim> \
  --definition <definition.json>
```

O resultado fica `DRAFT`. Uma run local contém, conforme a etapa, artefatos
como `contract.json`, `state.json`, `events.jsonl`, `capsule.json`, request
ledger e referências de evidência. `.gauntlet/` é estado local. O checkout deste
projeto o ignora, mas a instalação do plugin não altera o `.gitignore` do repo
consumidor. Antes da primeira captura ou `start`, um preflight read-only usa
`git check-ignore` e recusa persistência quando o checkout não ignora
`.gauntlet/` ou já tem paths desse namespace rastreados. O preflight nunca edita
`.gitignore` nem `.git/info/exclude`: adicione `.gauntlet/` a um deles e repita.
Diretórios fora de qualquer worktree Git continuam permitidos, pois não existe
índice capaz de rastrear seu estado local.

### 4.3 Aprovar uma vez pelo hash exato

O root apresenta objetivo, critérios, fronteiras, budget, versão e
`contract_hash`, terminando em `PLAN_READY`. Responda identificando aquele hash
completo. A aprovação operacional equivalente é:

```bash
python3 -m gauntlet_guto --store .gauntlet/runs approve \
  <run-id> --hash <contract-hash>
```

O comando rejeita hash stale. Uma aprovação válida muda `DRAFT` para `ACTIVE`,
registra `approved_at` e mantém o mesmo hash. Em seguida, o root vincula a run à
sessão atual:

```bash
python3 -m gauntlet_guto --store .gauntlet/runs activate \
  <run-id> --session-id <session-id-real-do-codex> --repository-root .
```

`activate` não é um segundo gate humano; é apenas binding local para recovery.

### 4.4 Emendar a definição

Se objective, criteria, proof contracts ou boundaries precisarem mudar:

```bash
python3 -m gauntlet_guto --store .gauntlet/runs define \
  <run-id> --definition <definition-v2.json>
```

A versão sobe, o hash muda, o estado volta a `DRAFT` e a aprovação anterior não
vale mais. Uma definição materialmente idêntica é rejeitada. O MVP detecta
mismatch entre `contract.json` e `state.json`; uma queda exatamente entre as
duas substituições ainda requer reparo/restauração explícito e está registrada
no backlog como B15.

## 5. Execução autônoma

Depois de `ACTIVE`, o root continua sem pedir autorização para cada comando,
build, teste ou verificação que já esteja dentro das boundaries. O orçamento
de admissão é de 7.200 segundos por run. O policy loop calcula e entrega ao worker e ao
verifier somente o tempo restante; o executor de cada comando deve aplicar esse
timeout. O budget é conferido novamente antes da verificação e evidência que
retorna depois do deadline não é aceita como checkpoint. Como a biblioteca não
pode matar um callback arbitrário, o root/runner é responsável por transformar
esse allowance em timeout real do comando.

### 5.1 Fast e solo

- **Fast lane:** sem invocação explícita, zero state, zero ativação, zero hook
  output e zero chamada de rede/modelo/subagent/critic. Existe um command hook
  local síncrono por prompt porque `UserPromptSubmit` não aceita matcher; a
  amostra local desta auditoria mediu aproximadamente 46 ms de mediana em 30
  execuções, sem transformar esse número em SLA ou gate de CI.
- **Solo:** um pacote pequeno ou acoplado fica no root. `available_slots` nunca
  é justificativa suficiente para spawn.
- **Probe first:** quando um check determinístico barato pode fechar o gap, ele
  precede trabalho de modelo.

Uma execução solo pode encerrar com `spawn_count == 0` e `critic_count == 0`.
Isso é comportamento esperado, não degradação.

### 5.2 Fan-out adaptativo

O root só despacha mais de um builder quando cada pacote declara e passa a
análise de independência para:

- dependências prontas;
- paths de escrita sem interseção;
- recursos exclusivos sem conflito;
- chaves de estado e decisão disjuntas;
- ownership e schema de retorno explícitos;
- economia estimada de wall-time maior que o overhead de spawn/join.

Pacotes acoplados ficam sequenciais com um único owner. Todo fan-out faz join
antes de integrar ou verificar. Children não criam outros children; a
profundidade prevista é um.

### 5.3 Specialists e reuso

| Papel | Permissão | Uso |
|---|---|---|
| root | roteia, integra e decide | sempre presente; default de execução |
| scout | read-only | descoberta factual estreita |
| advisor | read-only | uma decisão e seus trade-offs |
| builder | writer no ownership recebido | pacote realmente independente |
| critic | read-only e blind | somente trigger material |

Uma thread só é reutilizada quando run, versão do contrato, role, scope,
rubric, artifacts e finding-set continuam compatíveis. Se o host não suporta
reattach cross-session, o root abre thread nova com capsule curta; um ID antigo
não é tratado como promessa de resume.

### 5.4 Critic condicional

O critic é elegível somente quando existe pelo menos um destes triggers:

- julgamento subjetivo que o proof contract determinístico não resolve;
- risco material;
- evidência conflitante;
- hard failure persistente depois de uma estratégia realmente diferente;
- critic exigido explicitamente pelo contrato.

Ele recebe artefato, rubrica, critérios e evidence refs, não o raciocínio nem o
transcript do builder. O retorno é `PASS`, `FIX` ou `ABSTAIN`. `FIX` precisa citar
o critério e uma evidence ref fornecida. `PASS` nunca sobrepõe hard failure.
Input idêntico pendente ou já avaliado não inicia outra rodada.

### 5.5 Evidência, checkpoint e progresso

O verifier ladder começa por comando, lint, typecheck, query ou artefato e sobe
para browser/runtime evidence apenas quando aplicável. Toda evidência registra
a revisão do input e é isolada por `run_id + contract_hash`; evidência stale, de
outra run, de uma versão contratual anterior ou de outra revisão não fecha
critério.

Um candidato só substitui o best-known se os hard gates aplicáveis continuarem
verdes. Progresso exige mudança material em pacote, critério, evidência,
artefato ou blocker. A primeira tentativa sem delta exige estratégia diferente;
a segunda tentativa sem delta encerra como `NO_PROGRESS` preservando o partial.

## 6. Inspecionar, interromper e retomar

### 6.1 Inspeção read-only

```bash
python3 -m gauntlet_guto --store .gauntlet/runs status <run-id>
python3 -m gauntlet_guto --store .gauntlet/runs status
python3 -m gauntlet_guto --store .gauntlet/runs list
```

`status <run-id>` mostra run, sessão original, status, versão/hash, budget e o
receipt durável `approved_hash`/`approved_version`/`approved_at`. Somente
`approve` pode criar esse receipt; `PARTIAL`, `STOPPED` e `SATISFIED` o preservam,
enquanto uma emenda material volta a `DRAFT` e o limpa. `status` sem ID e `list`
retornam todas as runs. Esses comandos não mudam estado.

Para diagnóstico completo, use também os artefatos da própria run. O status
resumido não substitui capsule, events, evidence e backlog.

### 6.2 Pausa explícita de 24 horas

O comando `gauntlet-guto pause <run-id> --reason <texto>` usa 24 horas por padrão.
O vencimento não retoma a run: `gauntlet-guto resume <run-id>` é sempre explícito.
“Pausa” também continua sendo uma saída normal do lifecycle,
não um serviço em background:

- `PARTIAL`: alguma evidência passou, mas há gaps;
- `STOPPED`: nenhum critério ficou aceito ou um blocker impediu avanço;
- causas possíveis: `TIME_BUDGET`, `NO_PROGRESS`, `BLOCKED_EXTERNAL` ou
  `BLOCKED_HUMAN_DECISION`.

O root deve persistir best-known, gaps, backlog e resume cursor antes de parar.
Não edite `state.json` manualmente para simular uma pausa.

### 6.3 Mesma sessão

Com o binding ainda válido, `PreCompact` persiste uma capsule curta e
`SessionStart` reinjeta somente aquela run. Não há seleção por “run mais
recente”. Um repositório, run ou session ID diferente produz no-op.

O pedido e todas as emendas continuam verbatim no inbox durável, mas não são
despejados no contexto. Linhas `D[n]` são reconstruídas deterministicamente a
partir desse inbox; a escolha mais recente de cada ID prevalece e entra na
capsule com o número do request de origem. O limite é 24 decisões, com 320
caracteres por escolha; detalhe excedente permanece no request referenciado.

### 6.4 Nova sessão

O primeiro prompt de retomada precisa ter esta forma literal:

```text
$gauntlet-guto resume <run-id>
```

O hook aceita uma run `ACTIVE`, `PARTIAL` ou `STOPPED`, cria binding para a nova
sessão Codex e retorna a capsule curta. Ele rejeita/no-op para `DRAFT`, run
inexistente, repo errado ou identificador inválido. A sessão original continua
registrada no contrato; o binding novo é de lifecycle, não uma reescrita da
autoridade aprovada.

Uma run parada por budget esgotado não recebe mais 7.200 segundos por ser
retomada. Para continuar o trabalho além da fronteira aprovada, crie uma nova
run/definição em vez de ampliar o budget silenciosamente.

## 7. Hindsight opcional

### 7.1 Estado padrão e autoridade

`MemoryConfig.enabled` é `False`. Quando desligado, recall devolve `DISABLED`,
enqueue não escreve outbox e flush não faz chamadas. Quando ligado, cada hint é
marcado como não confiável e potencialmente stale. O verifier não depende da
porta de memória e Hindsight nunca altera um `FAIL` para `PASS`.

O MVP não fornece flag CLI ou arquivo `.env` para habilitar memória. Uma
integração host instancia a API Python explicitamente:

```python
from gauntlet_guto.config import MemoryConfig
from gauntlet_guto.lifecycle import MemoryLifecycle

memory = MemoryLifecycle(
    MemoryConfig(
        enabled=True,
        endpoint="http://127.0.0.1:8898/mcp/",
        bank_prefix="gauntlet-guto",
        recall_timeout_ms=2_000,
        recall_max_tokens=800,
        failure_threshold=2,
    ),
    outbox_path=".gauntlet/state/memory.sqlite3",
)
```

O endpoint precisa ser HTTP(S) loopback (`127.0.0.1`, `localhost` ou `::1`) e
incluir um path MCP. O timeout de recall não pode passar de 2 segundos; o
circuit breaker abre depois de duas falhas na mesma combinação repo/run.
`recall_max_tokens` conserva o nome do contrato, mas no MVP o parser aplica esse
número como um limite conservador de bytes UTF-8 do texto aceito; ele não mede
tokens do modelo.

### 7.2 Recall

```python
import asyncio
from gauntlet_guto.memory.contracts import MemoryQuery

outcome = asyncio.run(
    memory.recall(
        MemoryQuery(
            repository_identity="gutocarollo/gauntlet-guto",
            run_id="minha-run",
            criterion_id="criterion-1",
            text="Recupere uma lição causal para este critério.",
        )
    )
)
```

O transporte chama somente a tool MCP `recall`, com tags estritas de repo e
critério, budget `low` e tipos limitados. Timeout, payload inválido, falha de
transporte ou circuit aberto produzem um outcome degradado/vazio e a execução
continua.

### 7.3 Retain por outbox e flush explícito

Somente eventos derivados da allowlist podem entrar na outbox:

- plano aprovado;
- checkpoint aceito;
- aprendizado causal de tentativa;
- correção;
- resumo final.

Transcript integral, system prompt, tool dump, diff/log completo, auto-seed,
`reflect` e `deepen` não fazem parte do caminho. O `MemoryLifecycle` grava o
evento idempotente primeiro no SQLite local. O envio é explícito e fora do
caminho crítico:

```python
import asyncio

report = asyncio.run(memory.flush(limit=20))
telemetry = memory.telemetry()
print(report.attempted, report.delivered, report.failed, report.pending)
print(telemetry.pending, telemetry.inflight, telemetry.delivered)
```

`flush()` cria o bank se necessário e chama `retain` com `document_id`
determinístico. Falha ou timeout recoloca o item como `pending`; não bloqueia o
checkpoint nem muda o resultado da run. A outbox é state local, não deve ser
commitada.

### 7.4 Limitações e privacidade

- Gauntlet-Guto não inicia nem configura o servidor Hindsight.
- A política de provedor/custo interno do Hindsight pertence ao deployment do
  usuário, não ao core Gauntlet-Guto.
- O request ledger guarda o pedido verbatim localmente. Não inclua segredos no
  prompt; a política automática de redaction/exclusão ainda está no backlog.
- Hints antigos precisam ser confrontados com source SHA e evidência atual.
- `reflect`, `deepen`, mental models e auto-seed permanecem fora do MVP.

## 8. Falhas e comportamento esperado

| Sintoma | Significado | Próxima ação |
|---|---|---|
| Prompt comum não cria `.gauntlet/` | fast lane funcionando | nenhuma |
| `$gauntlet-guto` não aparece | plugin ausente/desabilitado ou cache stale | confira `codex plugin list`; reinicie Codex |
| Skill aparece, mas captura/reinject não roda | hook ainda não confiado ou Python ausente | abra `/hooks`, revise/confie; confirme `python3 --version` |
| `approve` diz hash mismatch | definição mudou ou hash está incompleto | rode `status`, revise a versão atual e aprove o hash exibido |
| `resume` de run draft é no-op | contrato ainda não foi aprovado | conclua `PLAN_READY` e aprove o hash atual |
| Outra run/sessão não é reinjetada | isolamento correto | use o repo certo e `$gauntlet-guto resume <run-id>` |
| `contract.json` e `state.json` divergem | update de definição foi interrompido | restaure/repare a geração; não force `ACTIVE` manualmente |
| Scheduler escolhe `DIRECT` com slots livres | independência não foi provada | mantenha sequencial ou declare ownership realmente disjunto |
| Critic retorna `ABSTAIN` | evidência insuficiente | produza evidência; abstention não é aprovação |
| Critic retorna `PASS` com hard failure | resultado inválido e rejeitado pela policy | corrija o hard failure e gere evidência fresca |
| Primeiro zero-delta | estratégia atual falhou | tente uma rota materialmente diferente |
| Segundo zero-delta | stop bounded | preserve partial/backlog e retome somente com nova informação |
| Deadline chega a zero | budget encerrado | preserve resultado; abra nova run se o escopo continuar |
| Hindsight timeout/falha | memória degradada, não core degradado | continue; inspecione telemetry/outbox depois |
| Outbox permanece `pending` | retain não foi entregue | corrija MCP e rode `flush()` novamente |
| Subagent antigo não pode ser retomado | capability cross-session ausente | abra thread nova com capsule curta |

Os hooks são fail-open para a conversa: um erro interno não bloqueia um prompt
comum. Para uma definição explicitamente hookada, porém, o receipt local fica
`failed` e `start` falha fechado; isso impede aprovar como verbatim um anchor que
o hook não observou. Uma run `PARTIAL` ou `STOPPED` não continua capturando até
uma nova invocação literal `$gauntlet-guto resume <run-id>`.

## 9. Benchmark e piloto

Execute o benchmark local:

```bash
python3 scripts/run_benchmarks.py --suite smoke
```

O artifact identifica versão, SHA, ambiente e denominador. O smoke contém seis
scenario-variant runs em três pares de ablation (`critic`, `fanout`, `memory`),
uma repetição por variante. Ele mede chamadas e decisões do **core
determinístico**, não trabalho real de modelo. `billing_tokens` fica `null`,
network/model calls ficam `false` e qualquer comparação é `INFERENCE_ONLY`.

Não publique “reduz tokens”, “economiza quota”, “é mais rápido” ou “supera
Orion/Guto” com base nesse smoke. A validação de uso por subscription exige o
piloto proposto em `tasks/plan.md`: pelo menos 20 tarefas reais estratificadas
(5 simples, 5 médias, 5 complexas, 5 de alto risco), com qualidade equivalente
ou melhor e observação honesta das métricas que a superfície expuser.

Os limiares do plano — recall reduzir repetição em 20%, Hindsight adicionar no
máximo 5% de tempo, critic precision de 70% e fan-out reduzir p50 em 30% — são
hipóteses de adoção. Não são resultados do MVP. Veja
[backlog explícito](backlog.md).

## 10. Validar um checkout

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python scripts/validate_package.py
.venv/bin/python -m pytest -q
.venv/bin/python -m build
```

O validator verifica manifests, skill, agents, provenance, links locais,
ausência de Council/Stop universal no pacote e a pendência explícita do adapter
Claude. Os testes cobrem fast lane, aprovação por hash, solo, adaptive, recovery
e Hindsight degradado. Um build verde prova a distribuição Python; a instalação
do plugin ainda precisa ser verificada na superfície Codex.

## 11. Limites que não devem ser preenchidos por suposição

- Não existe adapter Claude Code funcional; Codex não chama a subscription
  Claude e o projeto não compra API para simular isso.
- Não existe telemetria causal de billing/quota da subscription.
- Não existe dashboard ou background runner; `pause`/`resume` são estado local.
- Não existe Council obrigatório, reviewer count, second judge ou engine genérica
  de DAG. Há apenas o router pequeno do graph loop Guto executado pelo root.
- Não existe garantia de reattach cross-session de subagent.
- Não existe política pronta de redaction/exclusão de memória.
- Não existe claim de economia até o piloto real satisfazer qualidade e
  denominador.

Esses limites estão deliberadamente visíveis em [docs/backlog.md](backlog.md),
em vez de serem escondidos por defaults ou documentação aspiracional.
