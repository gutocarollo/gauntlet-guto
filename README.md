# Gauntlet-Guto

Gauntlet-Guto é o projeto de um loop adaptativo, explícito e orientado a evidência para trabalhos longos no Codex. O objetivo é obter a persistência útil da Marathon e a comparação builder/critic do Gauntlet sem transformar toda solicitação em Council, grafo fixo ou sequência universal de verificadores.

> **Estado atual:** o scaffold e o contrato arquitetural existem. O scheduler, os adapters de runtime, os perfis de verificação e a integração Hindsight descritos abaixo ainda não constituem uma implementação operacional completa.

## Contrato do produto

- Ativação somente por invocação explícita; uma pergunta comum não entra no loop.
- Uma aprovação humana congela objetivo, critérios, fronteira de autonomia e orçamento.
- Depois da aprovação, execução autônoma por até 2 horas, sem API de modelo paga pelo projeto.
- Zero subagents, zero critics e verificação mínima são resultados válidos para trabalho simples.
- Critic separado é condicional; Council e número fixo de rodadas não são requisitos.
- Estado durável local mantém pedido verbatim, objetivo e próxima ação atravessando compactações.
- Hindsight é memória derivada, opcional e fail-open; nunca é autoridade de aceite.

## Documentação auditável

- [Causa raiz do Orion's Belt](docs/audit/orions-belt-root-cause.md): dados medidos, limites causais e decisão nominal dos 21 mecanismos materializados.
- [Contrato do runtime](docs/architecture/runtime.md): lifecycle planejado, autoridade, scheduler adaptativo e ledger D1–D24.
- [Backlog explícito](docs/backlog.md): drifts e hipóteses que permanecem pendentes, inclusive Claude por subscription e telemetria empírica de quota.
- [Proveniência](PROVENANCE.json): snapshots inspecionados e decisão de clean-room.

## Fontes de projeto

O desenho compara a proposta original de [Gauntlet Loop](https://somethingbig.ai/gauntlet-loop), a leitura complementar do [Prompt Index](https://www.thepromptindex.com/ai-loop-engineering-gauntlet-loop-guide.html#three-elements), o [agent loop e prompt caching do Codex](https://openai.com/index/unrolling-the-codex-agent-loop/), a documentação oficial de [subagents do Codex](https://developers.openai.com/codex/subagents), os relatos de engenharia da Anthropic sobre [harnesses longos](https://www.anthropic.com/engineering/harness-design-long-running-apps) e [multi-agent research](https://www.anthropic.com/engineering/multi-agent-research-system), e a distinção Hindsight entre [recall e reflect](https://hindsight.vectorize.io/blog/2026/07/24/recall-vs-reflect).

Licença: MIT. Runtime alvo: Python 3.11+. Backend de build: `setuptools`.
