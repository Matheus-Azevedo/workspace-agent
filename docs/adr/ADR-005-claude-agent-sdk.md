# ADR-005 — Claude pelo Claude Agent SDK

**Estado:** Substituída pela [ADR-008](ADR-008-descontinuar-provedor-claude.md)  
**Data:** 2026-12-13

## Contexto

O runtime abre a run com o `cursor-sdk` ([ADR-001](ADR-001-processo-python-sdk.md)). O [ADR-004](ADR-004-aplicativo-unico.md), item 4, diz que não entra outro SDK. A pessoa quer usar o Claude, com a chave da API da Anthropic, no mesmo chat, na pasta cadastrada e com as conversas que o celular lista.

A extensão Claude Code no painel Extensões abre outro painel de agente, fora dessas conversas. A Anthropic não permite que produto de terceiro ofereça login do claude.ai.

## Decisão

1. O runtime passa a ter dois SDKs: `cursor-sdk`, o padrão, e `claude-agent-sdk`. O segundo entra só pela run, nunca pela extensão Claude Code.
2. O provedor é da conta. A conta em uso decide qual SDK abre a run. A conversa fica no provedor da conta em que nasceu.
3. O Claude autentica só pela chave da API do Console da Anthropic, conferida antes de gravar. Sem login do claude.ai, sem OAuth da assinatura.
4. A chave entra só no ambiente do subprocesso do agente. O diretório de configuração desse subprocesso fica no diretório desta cópia, por conta. O `~/.claude` da pessoa não entra.
5. Cliente, segredo, túnel e bridge continuam como no ADR-002 e no ADR-003. A chave Claude não vai para o celular, para o log nem para `api.cursor.com`.
6. Servidores MCP e plugins continuam do workspace, por conta. As skills continuam globais, com os grupos filtrados pelo provedor da conta. A run Claude recebe tudo isso pelo processo, como a do Cursor. Do plugin entram só servidores e skills. As regras de `.cursor/rules` entram na run Claude na hora, sem escrever arquivo na pasta.
7. A run Claude abre com o prompt de sistema `claude_code` do SDK, não com o prompt mínimo.
8. Detalhes da conta Claude mostra o gasto estimado das runs deste workspace, somado localmente, sem segredo novo. Uma chave Admin opcional, conferida antes de gravar e guardada na conta como a chave da run, serve só para ler o gasto da organização. Ela não entra na run, no celular nem no log.
9. Este ADR altera o item 1 do ADR-001 e o item 4 do ADR-004 só no ponto «sem outro SDK». O resto deles continua.
10. Com o [ADR-006](ADR-006-espacos.md), «a conta em uso» é a conta fixa do espaço. A conta Claude entra num espaço como a do Cursor. Os servidores MCP e os plugins ficam no espaço.

## Consequências

- O wheel do `claude-agent-sdk` traz o binário nativo do Claude Code. Onde não traz, a run Claude não abre e o log diz por quê.
- As sessões Claude ficam em `claude/<id da conta>/`, dentro do diretório desta cópia. Apagar a conta remove esse diretório.
- Bedrock, Claude Platform on AWS, Vertex e Foundry ficam para depois.
- A tela não chama o provedor de «Claude Code».
- Sessão e semanal da assinatura do claude.ai não aparecem: a chave de API não tem esses limites.
- Quem grava a chave Admin guarda na máquina uma credencial da organização inteira; o formulário diz isso.

## Referências

- `openspec/changes/archive/2026-12-19-claude-na-run/`
- https://code.claude.com/docs/en/agent-sdk/overview
- https://code.claude.com/docs/en/agent-sdk/python
- https://code.claude.com/docs/en/agent-sdk/cost-tracking
- https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api
