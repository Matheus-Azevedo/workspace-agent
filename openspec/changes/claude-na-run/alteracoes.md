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

## 2026-12-16 — Menu `/` pelo provedor

- A D21 só acrescentava `.claude/commands` na conta Claude. O menu junta três fontes (worktree, comandos e skills), a expansão usa a mesma lista de comandos e o celular tem uma rota de comandos. A D21 passa a dizer o que cada provedor lista nas três fontes, e o requisito vira «Menu / pelo provedor».
- Conta Cursor: só comandos e skills do Cursor; nada de `.claude`. Conta Claude: comandos de `.claude` (pasta, projetos filhos e máquina), grupo Claude e `.claude/skills/` da pasta, sem as skills internas do Cursor; os `.cursor/commands` do projeto continuam, porque a run recebe o texto já expandido.
- `expand_command`, `_slash_items` e `Runs.list_commands` recebem o provedor. Seis testes novos na task 4.6.

## 2026-12-16 — Revisão sobre `espacos` (#24)

A `espacos` será implementada antes desta change. Tudo o que dependia de «a conta em uso», da troca de conta na janela e de dados por conta na raiz passa a depender do espaço.

- **Provedor fixo no espaço** (D3, D4), escolhido pela pessoa entre três alternativas. `espaco.json` grava `provider` ao nascer, Escolher conta lista só contas do mesmo provedor, e o runtime monta uma porta só. Saem `ProviderPorts`, `ports.py` e `RunRequest.provider`. Entra o delta `chave` (MODIFIED «Conta fixa do espaço»). Recusadas: provedor que segue a conta, com histórico só para leitura; e oferta de espaço novo em Escolher conta.
- **Gasto da conta** (D24), decidido pela pessoa: dois espaços da mesma conta Claude somam no mesmo valor. `claude-spend.json` fica na raiz da cópia, ao lado de `accounts.json`, com `claude-spend.lock`, porque vários runtimes gravam nele. Detalhes diz «Gasto das runs desta conta em <mês>».
- **«Trazer de outro espaço»** (D16), escolhido pela pessoa entre quatro alternativas. O nome muda de «Trazer da conta». A pasta do plugin instalado é copiada para `plugins/` do espaço de destino; o plugin de Esta máquina mantém o caminho. Recusadas: plugins da máquina compartilhados, reinstalar da origem, e plugins fora do Trazer.
- **Contas no Início.** Adicionar conta Claude fica em Contas e em Novo espaço, com a escolha do provedor. Trocar fica em Detalhes, com confirmação da organização, porque a Anthropic não devolve e-mail nem organização. Apagar fica em Contas e deixa os espaços sem conta. Entra o MODIFIED «Conta e chave» em `configuracoes-do-editor`, para o Detalhes do espaço Claude não mostrar o consumo do Cursor.
- **Dados do espaço.** `CLAUDE_CONFIG_DIR` muda de `claude/<id da conta>/` para `espacos/<id>/claude/`, que sai com Apagar espaço. Também passam ao espaço `mcp.json`, `plugins/claude/`, `skills.json` (`cursorRules`) e `model.json` (chave `claude`). A chave `claude` continua porque a migração da `espacos` copia o `model.json` antigo, com a escolha do Cursor, para todos os espaços.
- **Várias raízes.** A run usa `cwd` na raiz principal e `add_dirs` com os outros diretórios. As regras do Cursor vêm de cada diretório, com o nome do diretório no nome da regra. O spike 1.2 ganha três perguntas: `add_dirs` e `resume`, `CLAUDE.md` dos diretórios extras, e dois clientes ao mesmo tempo.
- **Celular.** `/modelos` segue a D11 da `espacos` (ver a entrada seguinte).
- **Divergência com a spec `run` arquivada** (`e41a3a4`, entrega direcionar, enfileirar e paralelo). A change ainda dizia «uma run por vez nos dois provedores», com 409. O requisito passa a «Várias runs no espaço Claude», e a D22 mantém vivos os clientes de todas as runs em curso. O non-goal «duas runs, uma de cada provedor» sai.
- **Design.** Mudam `inicio.html` (provedor em Contas e em Adicionar conta) e a variante Claude de Detalhes em `editor.html`, nas tasks 2.3 e 2.4. O non-goal «sem mudança em `editor.html`» foi ajustado.
- **Tasks.** Continuam 33, com o mesmo número. Foram reescritas as tasks 1.1, 1.2, 1.4, 2.1, 2.3–2.6, 3.2, 3.5, 3.8, 4.1–4.6, 5.1–5.4, 6.1, 6.2 e 7.1. O grupo 5 passa a «Porta e run».
- **Testes.** Os testes de troca de conta deram lugar aos de espaço. Entraram também os testes de dois espaços da mesma conta, de origem apagada no Trazer, de run paralela e de regras de dois diretórios.

## 2026-12-16 — Modelos do celular pela regra da `espacos`

A `espacos` trocou o «espaço do celular» por uma regra que vale para qualquer espaço: lista unida dos modelos dos espaços, escolha do celular para chat novo quando o espaço tem o modelo, chat existente com o seu modelo (D11 da `espacos`, decidida com a pessoa).

- D9: o runtime Claude guarda a lista Claude em `modelos.json`, e a lista unida do celular passa a ter modelos do Cursor e do Claude. Um modelo Claude escolhido no celular não vale num espaço Cursor, e o contrário também; o chat novo usa a escolha do espaço.
- Requisito «Celular na mesma API» com o cenário novo «Modelo Claude num espaço Cursor». Task 6.1 e os testes da 6.1 mudam junto.

## 2026-12-16 — Spike sem chave (task 1.2)

Num venv à parte, fora do projeto, com o `claude-agent-sdk` 0.2.195 (Claude Code 2.1.348, Linux x86_64) instalado do PyPI. Só leitura do pacote: sem chave, sem rede para a Anthropic e sem executar o binário.

- `add_dirs` existe e vira um `--add-dir` por diretório; `session_id` vira `--session-id`; `resume` vira `--resume`.
- O servidor de comando aceita ficar sem `"type": "stdio"`, mas o tipo não tem `cwd`. O adaptador passa `env -C <cwd>` antes do comando quando há `cwd` (D14, Riscos).
- O binário fica em `claude_agent_sdk/_bundled/claude`, cerca de 300 MB, com `_bundled/claude.version`. É isso que o instalador confere (D23).
- `setting_sources` ausente lê `user` e `project`; a porta passa `["project"]` sempre.
- `env` vence o ambiente herdado nas chaves que define.
- Existem `interrupt`, `set_permission_mode` e `set_model` no cliente, e `total_cost_usd`, `usage` e `session_id` no `ResultMessage`.
- Entram com o pacote `anyio`, `jsonschema`, `mcp` (com `starlette`, `uvicorn` e `pydantic`) e `sniffio`.
- O que precisa de chamada real ficou na task nova 1.5, para o começo da implementação. São 34 tasks.
