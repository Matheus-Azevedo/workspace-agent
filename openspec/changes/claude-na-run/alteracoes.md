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

## 2026-12-14 — Instalador em máquina já instalada

- `scripts/instalar` só roda `pip install -e .` quando `check_pacote` falha, e hoje ele confere só o `cursor-sdk`. Numa máquina já instalada, o `claude-agent-sdk` não entraria. D23 e a task 1.4 passam a dizer que `check_pacote` falha sem o `claude-agent-sdk` na versão do `pyproject.toml`, com o teste `test_instalar_atualiza_maquina_ja_instalada`.
- O rótulo do passo `pacote` também está em `STEPS` de `installer.py`, e `test_15_3_script_and_runtime_list_the_same_steps` exige os dois iguais. `installer.py` entra nos arquivos impactados.
- O spike (task 1.2) confirma onde o wheel guarda o binário do Claude Code, para o aviso do instalador.

## 2026-12-14 — Gasto na conta Claude

- Detalhes da conta Claude deixa de ter só a frase do Console. Mostra o gasto estimado das runs deste workspace no mês, somado do `ResultMessage` em `claude-spend.json` (D24), e, com uma chave Admin opcional, o gasto da organização pela API de uso e custo da Anthropic (D25). O link do Console fica para créditos, teto mensal e limites (D10).
- Sessão e semanal não entram: são limites da assinatura do claude.ai, que esta change não usa, e não existem para chave de API.
- A chave da run não lê o gasto da organização; os relatórios pedem chave Admin. Ela fica opcional, conferida antes de gravar, em `accounts.json` (`adminKey`), escondida em Logs por `secrets_in` e fora do `env` da run.
- Tasks novas: 2.5, 2.6, 2.7 e 3.9 (33 no total). O spike ganhou duas perguntas: se `total_cost_usd` é do turno ou da sessão, e se o Parar traz custo.
- Non-goals: «custo por run na tela» passa a «custo por run no chat»; sessão e semanal entram como fora de escopo.
