## Context

O processo Python é o runtime. `sdk_run.py` (`SdkPort`) abre o `cursor-sdk` com runtime `local` e `cwd` na pasta, um par ponte e cliente por conta e pasta. `Runs` (`runs.py`) recebe uma porta só e chama `open`, `send`, `resume`, `live`, `steer`, `pull`, `cancel` e `close`. A conversa nasce na pasta e na conta em uso (`Runs.scope()`), e `conversations.json` grava id do agente, pasta, conta e fio, sem chave.

As contas ficam em `accounts.json`, `0600`, pelo `copy_store.py`. O arquivo guarda a lista, o id em uso e, no topo, uma cópia da chave da conta em uso (`write_accounts`). `read_platform_key` lê essa cópia do topo, e é ela que vai para `api.cursor.com` na lista de modelos (`models.py`), no consumo (`usage.py`) e na run.

A decisão de integrar o Claude já foi tomada: entra pelo runtime, com o pacote Python `claude-agent-sdk` e a chave da API do Console da Anthropic. A extensão Claude Code no painel Extensões fica de fora. O login do claude.ai fica de fora: a Anthropic não permite que produto de terceiro ofereça esse login.

O ADR-004, item 4, diz que não entra outro SDK, e a `CONVENCOES-APP.md` repete. Esta change é o desvio, e o desvio pede o ADR-005.

## Goals / Non-Goals

**Goals:**

- Conta Claude na aba Conta, com a chave conferida antes de gravar e nunca mostrada.
- Run Claude na pasta cadastrada, no mesmo chat, com Parar, direcionar, continuar e retomar.
- A chave Claude só no subprocesso do agente. Nunca em `api.cursor.com`, no log, no celular ou no ambiente do processo.
- Nenhuma mudança para quem só usa o Cursor.

**Non-Goals:**

- Os itens de Non-goals da `proposal.md`.
- Implementar nesta passagem.

## Decisions

### D1. Provedor por conta, lista mista

Cada conta de `accounts.json` ganha `"provider": "cursor" | "claude"`. Conta sem o campo é `cursor`. Não há migração: o arquivo de hoje continua válido. A chave continua em `key`, no mesmo arquivo `0600`.

Alternativa recusada: um arquivo irmão `claude-accounts.json`. Partiria `activate`, `signOut`, `erase` e o escopo do chat em dois lugares, e a regra «uma conta em uso» passaria a ter duas fontes.

### D2. A cópia da chave no topo é só do Cursor

`write_accounts` passa a copiar a chave para o topo só quando a conta em uso é `cursor`. Com uma conta Claude em uso, o topo fica sem `key`, `read_platform_key` devolve `None` e nada que fala com `api.cursor.com` recebe a chave da Anthropic. Isso fecha o vazamento que existiria se a cópia do topo seguisse a conta em uso.

A run passa a ler a chave por `active_account(path)`, que devolve id, provedor e chave da conta em uso. O nome `read_platform_key` continua com o sentido de hoje, a chave do Cursor em uso.

### D3. Uma conta em uso por vez. Sem seletor novo no chat

O seletor de provedor é a conta em uso, escolhida na aba Conta como hoje. O chat já troca abas e histórico quando a conta muda (`accountSwitch` em `chat.html`, `_CHAT_SCOPE_ACTIONS` em `http.py`). A conversa fica no provedor da conta em que nasceu, porque não muda de conta.

No chat, o que muda é o seletor de modelos: com conta Claude em uso, ele lista os modelos Claude. O compositor ganha só o rótulo do provedor no topo da lista de modelos («Claude Agent»), sem botão novo.

Alternativa recusada: um seletor Cursor ou Claude no compositor. Mudaria `docs/design/editor.html`, permitiria conversa de uma conta rodando com o provedor de outra e quebraria «Uma conversa SHALL NOT mudar de conta».

### D4. Um roteador na frente das duas portas

Novo `ports.py` com `ProviderPorts`, que tem a mesma interface que `Runs` já usa. `open` e `resume` escolhem a porta pelo provedor da conta do pedido (`RunRequest.provider`, preenchido por `Runs` a partir de `active_account` ou da conta da conversa). `send`, `steer`, `pull`, `cancel` e `live` escolhem pela forma do id do agente: o id de agente Claude começa com `claude-`. O id do Cursor começa com `agent-` e as abas vazias com `draft-`. Assim a conversa restaurada de `conversations.json` acha a porta certa sem campo novo.

`Runs` continua com uma porta. `__main__.py` monta `ProviderPorts(SdkPort(), ClaudePort())` e liga `questions`, `skills_for`, `read_skill` e `on_change` nas duas. `servers_for` só vai para `SdkPort`.

### D5. `ClaudePort` com `ClaudeSDKClient`

Novo `claude_run.py`, espelho de `sdk_run.py`: uma thread com laço `asyncio`, o import de `claude_agent_sdk` dentro dos métodos e um inbox por run que `pull` esvazia. Um `ClaudeSDKClient` por agente, guardado enquanto o processo vive.

| Ação da porta          | Chamada no SDK                                                                                                                                                                             |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `open`                 | gera um uuid, monta `ClaudeAgentOptions(session_id=uuid, …)`, `connect()`, `query(prompt)`. O id do agente é `claude-<uuid>`. Uma tarefa lê `receive_response()` até o `ResultMessage`     |
| `send` (run parada)    | `query(prompt)` no mesmo cliente. Novo id de run                                                                                                                                           |
| `steer` (run em curso) | `query(texto)` no mesmo cliente, que entra na próxima fronteira de turno. Se o spike (task 1.2) mostrar que o SDK não aceita, `steer` devolve falso e o chat mostra a recusa que já existe |
| `cancel`               | `interrupt()`. O estado vai a `cancelled`                                                                                                                                                  |
| `resume`               | novo cliente com `ClaudeAgentOptions(resume=uuid, cwd=pasta, …)` e `query(prompt)`                                                                                                         |
| `live`                 | o cliente desse agente está conectado neste processo                                                                                                                                       |
| `close`                | `disconnect()` em cada cliente e o fim do laço                                                                                                                                             |

O id de run é local (`claude-run-<n>`), porque o SDK não tem objeto run. Se o spike mostrar que `session_id` não pode ser fixado na abertura, o adaptador lê o id da sessão no `SystemMessage` de `init` ou no `ResultMessage` e guarda o par id local e sessão no fio, no campo `session`. A decisão de prefixo `claude-` não muda.

Opções fixas da abertura:

- `cwd`: a pasta, ou o checkout da worktree, como hoje.
- `env`: `ANTHROPIC_API_KEY` com a chave da conta, `CLAUDE_CONFIG_DIR` com `<raiz>/claude/<id da conta>/` (modo `0700`) e vazio em `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX` e `CLAUDE_CODE_USE_FOUNDRY`. O `env` do SDK é somado ao ambiente herdado, então o processo não precisa exportar nada.
- `setting_sources=["project"]`: o `CLAUDE.md` e o `.claude/` da pasta entram, como as regras da pasta entram no Cursor. O `~/.claude` da pessoa não entra, nem o login dela.
- `include_partial_messages=True`, para o texto chegar aos pedaços.
- `permission_mode`: `plan` no modo Plan; `acceptEdits` nos outros, com `can_use_tool` que aprova as ferramentas, como a run do Cursor já faz sem perguntar. É a paridade com `Runs._sdk_mode`, que só distingue Plan.
- `mcp_servers={"workspace": create_sdk_mcp_server(...)}` com `read_skill`, a mesma ferramenta de skills ligadas de `sdk_run.py`.
- `model`: o id escolhido, ou nada quando a escolha é Padrão.

### D6. Pergunta com alternativas

O Claude pergunta pela ferramenta `AskUserQuestion`. `can_use_tool` intercepta essa ferramenta, converte `questions[].question`, `options[].label` e `multiSelect` para o formato de `questions.py` (`parse_items`) e chama `Questions.ask`. A run fica segura até a resposta. A volta é `PermissionResultAllow(updated_input={..., "answers": {pergunta: rótulo}})`. Pular devolve `PermissionResultDeny` com a frase «A pessoa pulou a pergunta.» e sem `interrupt`.

### D7. Mensagens do SDK para o fio

| Mensagem do SDK                             | Linha do fio (`RunLine`)                                                                                                                       |
| ------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `StreamEvent` com `text_delta`              | `assistant`, `delta=True`                                                                                                                      |
| `StreamEvent` com `thinking_delta`          | `thinking`, `delta=True`                                                                                                                       |
| `AssistantMessage` → `TextBlock`            | `assistant`, se o texto não veio em pedaços                                                                                                    |
| `AssistantMessage` → `ThinkingBlock`        | `thinking`, se não veio em pedaços                                                                                                             |
| `ToolUseBlock` `TodoWrite`                  | `todos`, com `content` e `status` de cada item                                                                                                 |
| `ToolUseBlock` `ExitPlanMode`               | `plan`, com `input.plan`                                                                                                                       |
| `ToolUseBlock` `mcp__workspace__read_skill` | `tool` com nome `skill`                                                                                                                        |
| `ToolUseBlock` `AskUserQuestion`            | nenhuma: a pergunta já entrou por `can_use_tool`                                                                                               |
| outro `ToolUseBlock`                        | `tool`, nome da ferramenta e alvo lido de `file_path`, `path`, `pattern`, `command`, `url`, `query` ou `description`. `call` é o `id` do bloco |
| `UserMessage` → `ToolResultBlock`           | atualiza o estado da linha `tool` com o mesmo `call`: `completed`, ou `error` quando `is_error`                                                |
| `ResultMessage`                             | `status`: `finished`, ou `error` quando `is_error`. Custo e uso não entram no fio                                                              |
| `SystemMessage`                             | nenhuma                                                                                                                                        |

As funções de mapeamento ficam puras e sem import do SDK, como `lines_from_message` e `lines_from_delta`, e leem os campos com `getattr`. O teste usa objetos falsos.

### D8. Validar a chave Claude antes de gravar

Novo `claude_keys.py`. `confirm_claude_key(secret, open_url=None)` faz `GET https://api.anthropic.com/v1/models` com `x-api-key` e `anthropic-version: 2023-06-01`, por `urllib`, como `keys.confirm_account`. 200 é aceita, 401 recusada, 403 proibida, rede ou outro código é offline. A mesma resposta dá a lista de modelos (`id`, `display_name`). Nada é gravado se não for aceita.

A API não devolve nome nem e-mail da conta. O nome é o que a pessoa escreve. O e-mail fica vazio. Detalhes mostra «Chave gravada» e Trocar e Apagar, nunca a chave nem um pedaço dela.

A conta do Cursor continua sendo gravada como hoje.

### D9. Modelos da conta Claude

A lista vem de `GET /v1/models` com a chave da conta em uso, na mesma rota da janela que hoje lista os do Cursor. A primeira linha é Padrão: sem `model`, o SDK escolhe. A escolha fica em `model.json`, na chave `claude`, para não misturar com a escolha do Cursor no topo do arquivo. Sem parâmetros de modelo nesta change. `decide_model`, o aviso de limite e a troca para o Composer não rodam para conta Claude.

### D10. Detalhes sem consumo inventado

A conta Claude não tem período nem percentagens. Detalhes diz «O consumo desta conta fica no Console da Anthropic.» e traz o link `https://platform.claude.com/`, com o ícone de abrir fora, no mesmo estilo do link do Cursor. `usage.py` não é chamado para conta Claude.

### D11. MCP fora desta change

Os servidores ligados em MCP e plugins não entram na run Claude. A aba, com conta Claude em uso, diz «Os servidores desta aba entram só na run do Cursor.». A ferramenta de skills ligadas entra, porque é do próprio processo.

### D12. Nome na tela

O rótulo é «Claude Agent» no seletor e «Claude» na aba Conta. A diretriz da Anthropic não permite «Claude Code» nem visual que imite o Claude Code em produto de terceiro.

### D13. Apagar e Sair

Apagar uma conta Claude remove a chave, as conversas, o perfil `browser/<id>/` (que existe por conta, como hoje) e `claude/<id>/`, que guarda as transcrições das sessões. Sair deixa `claude/<id>/` no disco, como deixa as conversas.

### D14. Falhas

- Binário ausente (`CLINotFoundError`): a run responde 502 «A run não começou.» e o log diz «O Claude Agent não foi encontrado nesta máquina.».
- `ProcessError`: a linha `status` vai a `error`. O `stderr` não entra no log, porque pode trazer trecho do ambiente.
- Chave recusada na run: `ResultMessage` com erro vira `status` `error`. O log não traz a chave.

## Risks / Trade-offs

- `steer` pode não ter equivalente direto → spike 1.2; sem ele, a recusa que já existe aparece e nada quebra.
- O subprocesso pode gravar algo derivado da chave em `CLAUDE_CONFIG_DIR` → teste que procura a chave em `claude/<id>/` depois da run (com SDK falso) e conferência manual no spike.
- `can_use_tool` aprova tudo fora do Plan → é a paridade com a run do Cursor de hoje. Uma aprovação na tela fica para outra change.
- Wheel sem binário em outra arquitetura → `CLINotFoundError` tratado; o README diz para instalar o Claude Code nativo.
- Duas árvores de sessão (`~/.cursor` e `claude/<id>/`) → a do Claude fica dentro do diretório desta cópia e sai com Apagar.

## Migration Plan

Sem migração. Conta sem `provider` é Cursor. `model.json` sem `claude` usa Padrão para conta Claude. `conversations.json` não muda de forma.

## Open Questions

Resolvidas pelo spike da task 1.2, sem mudar as decisões acima:

- `ClaudeAgentOptions.session_id` fixa o id na abertura?
- `query()` durante `receive_response()` entra como direcionamento?
- `interrupt()` fecha a resposta com `ResultMessage` ou só encerra o iterador?
