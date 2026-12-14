# Alterações durante a construção

A change foi proposta em 2026-12-13, sem código.

O spike da task 1.2 anota aqui o que confirmou sobre `session_id`, direcionar com `query()`, `interrupt()` e `CLAUDE_CONFIG_DIR`, e o que mudou em `design.md` por causa disso.

## 2026-12-14 — Revisão da proposta, antes do código

- MCP e plugins saem do fora de escopo. Servidores e plugins já eram por conta em `mcp.json`, o OAuth é do próprio workspace e `run_config` já devolve o formato de `mcp_servers` do SDK. A run Claude recebe os ligados da conta Claude, com `allowed_tools`, porque `acceptEdits` não aprova ferramenta MCP (D14).
- Entram «Trazer da conta» (D16), o catálogo de plugins pelo provedor com `anthropics/claude-plugins-official` (D17), as skills pelo provedor (D15) e a ponte das regras do Cursor sem escrever na pasta (D18), a pedido.
- A run Claude passa a abrir com o preset `claude_code`: sem `system_prompt`, o SDK usa um prompt mínimo, sem as instruções de segurança do Claude Code (D5).
- Do plugin entram só servidores e skills; comandos, subagentes, hooks e a opção `plugins` do SDK ficam fora, para tudo passar pelos interruptores da aba.
- Tasks renumeradas: o grupo 4 novo é MCP, plugins, skills e regras; roteador e run passa a 5, chat a 6, caderno a 7.

## 2026-12-14 — Última checagem contra o código de hoje

- Plano: no modo Plan o Claude pede `ExitPlanMode`, e aprovar faria ele editar sem Construir. A porta nega no Plan e Construir passa a `acceptEdits` (D19).
- Modo e modelo trocados no meio da conversa: o cliente Claude nasce com opções fixas; a porta aplica `set_permission_mode` e `set_model` antes de cada envio (D20). `_set_model` também deixa de rodar o limite do Cursor na conta Claude.
- Celular: `GET`/`POST /modelos` usavam a chave do topo e dariam 409 com conta Claude; passam a seguir a conta em uso, com a mesma forma de resposta, para o app `../cloud-agent` não mudar (D9).
- `/best-of-n` usava a lista guardada do Cursor; passa à lista do provedor (D9).
- `scripts/instalar` só conferia o `cursor-sdk`; passa a conferir o `claude-agent-sdk` e o binário (D23).
- Menu `/` ganha `.claude/commands` na conta Claude (D21). `AGENTS.md` entra na ponte quando a pasta também tem `CLAUDE.md` (D18). Só dois subprocessos vivos (D22). Relogar some na conta Claude (D12). `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` no `env` (D5).
- Conferido sem mudança: Logs e `conversations.json` já escondem a chave Claude (`secrets_in` junta todas as contas); voz usa o Google; Repositórios não entram na run; worktree já usa o `cwd` do checkout; a pergunta usa o mesmo `Questions` que `skills-na-run` levará ao celular.
