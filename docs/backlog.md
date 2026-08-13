# Backlog explícito

Status em 2026-08-13: itens abaixo estão **abertos**. Este arquivo registra drifts, hipóteses e integrações deliberadamente adiadas; sua presença não significa implementação.

| ID | Pendência | Por que não está resolvida agora | Prova para fechar |
|---|---|---|---|
| B01 | Adapter Claude Code por subscription | D3 exige provider-neutralidade, mas o MVP é Codex-first. Uma execução Codex não possui integração aprovada para acionar a subscription Claude e o projeto não comprará API de modelo. | Execução real iniciada na superfície Claude, usando somente subscription, passando o mesmo contract e journeys sem branches falsos. |
| B02 | Telemetria empírica da quota de subscription | A UI/traces observados não fornecem billing causal por fase. Converter tokens em dólar de API seria uma métrica diferente do problema do usuário. | Protocolo repetível que registre início/fim, quota visível, duração, tool calls, compactações, threads e modelos, com caveat da UI. |
| B03 | Mental models, `reflect` e `deepen` no Hindsight | O snapshot local mostrou latência/falha relevante e nenhum bank inicial. A fonte do Hindsight recomenda `recall` no hot path e síntese apenas ocasional. | Benchmark por operação, timeout/fail-open provado, bank isolado e evidência de ganho sobre capsule local. |
| B04 | Drift de UI evidence | O template Orion contém gate condicional, mas `ui-evidence-gate` não estava nos mecanismos materializados do Codex auditado. | Inventário Claude/Codex renderizado e teste de instalação que prove profile UI, manifest e comportamento quando desligado. |
| B05 | Paridade do clarification gate | A materialização Codex observada tinha `clarification-stop-gate`; o gate completo de `clarification-plan` permanece condicional/Claude-oriented. | Profile condicional com fixture de decisão material, pergunta não material e execução AUTO_DECIDE, sem Stop global. |
| B06 | Artefatos brutos da auditoria histórica | O plano aprovado consolida traces, benchmark no-op e observações MCP, mas os brutos não foram publicados neste repositório. | Manifest assinado/hashado com comandos, outputs redigidos, relógio e metodologia; nenhuma credencial ou prompt privado. |
| B07 | Replay contrafactual Orion × Guto × Gauntlet | Não existe comparação controlada; o ganho de Gauntlet-Guto é hipótese. | Suite de tarefas simples, acopladas e paralelizáveis no mesmo checkout/critério/modelo disponível, com múltiplas repetições e relatório de variância. |
| B08 | Reuso de threads entre retomadas | A API nativa pode reutilizar subagent vivo na sessão, mas persistência/reattach entre sessões ainda não tem contrato portátil. | Capability probe por runtime; teste de reuse compatível, fallback para thread novo e capsule delta sem duplicar ownership. |
| B09 | Instrumentação de prompt stability | A OpenAI documenta prefixo exato e causas de cache miss; o projeto ainda não mede hashes de prefixo/toolset/sandbox por tentativa. | Eventos com hashes não sensíveis e teste que detecte mutação do prefixo estável sem armazenar conteúdo privado. |
| B11 | Perfis instaláveis de gates | A matriz decide preservar/adaptar/rejeitar, mas nenhum renderer de profiles foi provado. | Instalação limpa em repo temporário com core mínimo e opt-ins `ui`, `design-system`, `security`, `council` e `doctor`. |
| B12 | Licença e clean-room contínuos | `PROVENANCE.json` registra fontes, mas slices futuros podem introduzir conteúdo incompatível por acidente. | Scan de proveniência em release, headers/atribuição quando necessários e revisão de todos os arquivos portados. |
| B13 | Segurança de inbox/Hindsight | Prompt verbatim pode conter segredo; enviar automaticamente a memória externa amplia exposição. | Política de retenção, redaction testada, exclusão por run e integração Hindsight desligada por padrão/fail-open. |
| B14 | Workbench/live progress | A referência Gauntlet sugere acompanhamento sem interromper o agente; a forma mínima no terminal/repo ainda não foi escolhida. | View read-only derivada de `state.json`/events, sem virar segunda autoridade e sem polling caro. |
| B15 | Amendment multi-file crash consistency | T04 substitui `contract.json` atomicamente e depois `state.json`; uma queda entre as duas operações deixa mismatch detectável, mas exige reparo. | API do store que publique contract+state como uma geração única ou journal de recovery, com fault injection entre todas as etapas. |

## Ordem proposta

1. Instrumentar prefixo e medição de subscription sem billing inventado (B02, B09).
2. Rodar replay controlado (B07) antes de aumentar fan-out ou critic depth.
3. Provar profiles e drifts de gates (B04, B05, B11).
4. Só então avaliar operações avançadas do Hindsight e adapter Claude (B01, B03).

Qualquer drift novo descoberto durante implementação entra aqui com owner, prova de fechamento e impacto; ele não pode ser apagado de uma view para fazer o run parecer verde.

## Fechado no MVP

| ID | Item | Evidência de fechamento |
|---|---|---|
| B10 | Scheduler e verifier ladder operacionais | `tests/unit/test_scheduler.py`, `tests/functional/test_checkpoint.py` e `tests/e2e/` cobrem decisões direct-first, falha injetada, resume e J0–J5; `artifacts/evidence/T18/junit.xml` registra `7 passed`. |
