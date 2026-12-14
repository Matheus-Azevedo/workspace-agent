# Code spec — `claude-na-run`

Rastreio: RF-003, RF-004, RF-005, RF-007, RNF-001, RNF-004 / tasks 1.1 a 7.1, com 2.5 a 2.7 e 3.9

## 1. Código atual (lido)

- `src/workspace_agent/sdk_run.py` — `SdkPort`: laço `asyncio` numa thread, import do `cursor-sdk` dentro dos métodos, ponte por par conta e pasta, `open`/`send`/`resume`/`live`/`steer`/`pull`/`cancel`/`close`, inbox por run, `lines_from_message` e `lines_from_delta` puras, ferramentas do processo `read_skill` e `ask_question`.
- `src/workspace_agent/runs.py` — `RunRequest` (`api_key`, `cwd`, `prompt`, `model`, `account`, `agent_id`, `mode`), `Runs.create` com 409 para run em curso e para falta de chave, `_continue` que escolhe `resume` quando `live` é falso, `_steer` com 422, `_prepare_model` com `decide_model` e o Composer, `_sdk_mode` que só distingue Plan, `restore` de `conversations.json`.
- `src/workspace_agent/copy_store.py` — `read_accounts`, `write_accounts` (cópia da chave da conta em uso no topo, `0600` quando há chave), `put_account`, `sign_out`, `erase` (perfil, conversas, MCP e tokens), `read_conversations` e a gravação do fio sem `key`/`secret`/`token`.
- `src/workspace_agent/copy_store.py` (`secrets_in`, `sign_out`, `erase`) — `secrets_in` junta só `key` de cada conta; `sign_out` tira a conta de `accounts.json` (e a chave com ela); `erase` chama `sign_out` e filtra `conversations.json`, `mcp.json` e `repositorios.json` pela conta.
- `src/workspace_agent/usage.py` (`PeriodCache`) — `PeriodCache(key_of, read=read_period, background=None, ttl=60.0)`: lê em segundo plano por conta, devolve `LOADING` enquanto lê, guarda o valor por `ttl`, `forget(conta)`; `http.py` liga `usage.PeriodCache(settings.key_of)` em `settings.usage`, e `_detail` desenha `loading`/`unread`.
- `src/workspace_agent/keys.py` — `read_platform_key` lê a chave do topo; `confirm_account` confere em `https://api.cursor.com/v1/me` por `urllib` com `open_url` injetável.
- `src/workspace_agent/editor_settings.py` — `_public_accounts`, `_detail` (consumo, link `DASHBOARD`, Trocar e Apagar), `_activate`, `_add` (grava sem conferir), `_set_key`, `key_of`, `servers_for_run`, `run_skills`, `read_skill`.
- `src/workspace_agent/http.py` — `_read_models` e `_save_models` usam `read_key` e `list_models`; `_CHAT_SCOPE_ACTIONS` faz o chat recarregar em `activate`, `addAccount`, `signOut` e `erase`.
- `src/workspace_agent/__main__.py` — `start` monta `Runs` com `read_platform_key`, `SdkPort()` e `read_account = existing_active_id`; liga `questions`, `servers_for`, `skills_for` e `read_skill` quando a porta é `SdkPort`.
- `editor-extension/configuracoes.html` — o formulário de conta manda `addAccount` com `id`, `name`, `email` e `key`; Trocar manda `replaceKey`.
- `editor-extension/extension.js` — avisa o chat (`switching`/`reload`) nas ações de escopo.
- `src/workspace_agent/mcp_servers.py` — `run_config` já devolve `{"type": "http"|"sse", "url", "headers"}` (com `secret` virando `Authorization: Bearer`) ou `{"command", "args", "env", "cwd"}`; `run_servers` filtra por `account`, `enabled` e plugin ligado; `is_private` trata `secret`, `env`, `headers` e `oauth` como sensíveis; o OAuth dos servidores é do próprio workspace.
- `src/workspace_agent/plugins.py` — catálogo de `cursor/plugins` (`MARKETPLACE_INDEX`, `catalog` só aceita `source` sem barra), `install_marketplace` por `sparse-checkout` em `plugins/<source>`, `install_repository`, `read_manifest` que já aceita `.claude-plugin/plugin.json`, `plugin_skills` e `plugin_servers` (já troca `${CLAUDE_PLUGIN_ROOT}`).
- `src/workspace_agent/editor_settings.py` (MCP e skills) — `_servers`/`_plugins` em `mcp.json`, `_mine` por conta, `_add_server` (recusa nome repetido), `_toggle_server`, `_enter` (login no perfil da conta), `_add_plugin`/`_install_later`/`_register_plugin`, `_search_market`, `servers_for_run`, `machine_skill_roots` (Cursor, plugin e agente), `_skills_public` (grupos Cursor, Plugin, Agente, Suas), `run_skills` (com `seen`), `read_skill` com `SKILL_LIMIT`.
- `src/workspace_agent/__main__.py` (`_context_bits`) — já lê `.cursor/rules/*` da pasta como texto para o Context Usage.
- `src/workspace_agent/commands.py` — `listed_commands` junta `~/.cursor/commands` e `.cursor/commands` (a pasta vence); a expansão acontece em `Runs._for_agent`, antes da porta.
- `src/workspace_agent/runs.py` (`_set_mode`, `_set_model`, `_build`, `/best-of-n`) — o modo fica só na conversa; `_set_model` roda `decide_model`; `_build` muda para Agente e envia `BUILD_PROMPT`; `/best-of-n` usa `read_models()`, a lista guardada do Cursor.
- `src/workspace_agent/http.py` (`HomeListener`) — `GET`/`POST /modelos` do celular usam `read_key` (= `read_platform_key`) e respondem 409 sem chave.
- `src/workspace_agent/models.py` (`models_document`, `choice_from_body`) — forma `{failed, models: [{id, displayName, parameters}], choice: {id, params}}`, com `auto` para nenhum modelo.
- `src/workspace_agent/speech.py` — a transcrição usa o Google; não depende do provedor.
- `scripts/instalar` — confere só a versão do `cursor-sdk` (linhas 40 e 215) e diz «workspace-agent e cursor-sdk no .venv». `run_step` chama `check_<passo>` e só roda `fix_<passo>` quando a conferência falha; `fix_pacote` roda `pip install -e .` (ou `uv pip install`), que lê o `pyproject.toml`.
- `src/workspace_agent/installer.py` — `STEPS` repete o rótulo do passo `pacote` («workspace-agent e cursor-sdk no .venv»); `tests/test_instalar.py::test_15_3_script_and_runtime_list_the_same_steps` exige a lista do script (`--lista`) igual a `STEPS`.
- `pyproject.toml` — dependência única `cursor-sdk==1.5.3`; Python `>=3.11`.

## 2. ANTES / DEPOIS

**ANTES (`copy_store.py`):** conta sem provedor; o topo de `accounts.json` copia a chave de qualquer conta em uso.
**DEPOIS:** cada conta tem `provider`, ausente lido como `cursor`. O topo só copia a chave quando a conta em uso é `cursor`. Novo `active_account(path)` devolve id, provedor e chave. `erase` também remove `claude/<id>/`.

**ANTES (`editor_settings._detail`):** para qualquer conta, `self.usage(conta)` lê o período do Cursor e Detalhes mostra plano, percentagens e renovação.
**DEPOIS:** para conta Claude, `_detail` não chama `self.usage`. Lê `claude_spend.month_of(conta)` (local) e, se a conta tem `adminKey`, `self.org_cost(conta)` (um `PeriodCache` com `read_org_cost` e `ttl` 900). Mostra as linhas da D10, «Adicionar chave Admin» ou «Chave Admin gravada» com Trocar e Retirar.

**ANTES (`copy_store.secrets_in`):** junta só `key`.
**DEPOIS:** junta `key` e `adminKey`. `erase` filtra também `claude-spend.json` pela conta.

**ANTES (`keys.py` / `editor_settings._add`):** a aba grava a conta sem conferir a chave.
**DEPOIS:** com `provider` `claude`, `_add` e `_set_key` chamam `confirm_claude_key` (novo `claude_keys.py`) e só gravam com `accepted`. O caminho do Cursor não muda.

**ANTES (`sdk_run.py`):** única porta.
**DEPOIS:** continua igual. Novo `claude_run.py` com `ClaudePort` e as funções puras `lines_from_claude` e `lines_from_stream_event`. Novo `ports.py` com `ProviderPorts`.

**ANTES (`runs.py`):** `read_key` é a chave do topo; `_prepare_model` sempre roda o limite do Cursor.
**DEPOIS:** `Runs.read_run_key` devolve a chave da conta em uso pelo provedor; `RunRequest.provider` existe; `_prepare_model` devolve a escolha Claude sem `decide_model` quando a conta é Claude.

**ANTES (`http.py`):** a lista de modelos vem do Cursor com a chave do topo.
**DEPOIS:** com conta Claude em uso, a lista vem de `GET https://api.anthropic.com/v1/models` e a escolha grava `model.json["claude"]`.

**ANTES (`__main__.py`):** `SdkPort()` direto em `Runs`.
**DEPOIS:** `ProviderPorts(SdkPort(), ClaudePort(config_root=<raiz>/claude))`, com pergunta, skills e `on_change` ligados nas duas.

**ANTES (`configuracoes.html`):** formulário sem provedor.
**DEPOIS:** escolha Cursor ou Claude; para Claude, nome e chave da API, sem e-mail e sem botão de entrar.

**`chat.html`:** `TBD` — só o trecho de troca de conta foi lido (`accountSwitch`, `contaAtual`). O seletor de modelos e o aviso de limite precisam ser lidos antes da task 6.2.

**ANTES (`editor_settings.servers_for_run`):** só a porta do Cursor recebe.
**DEPOIS:** as duas portas recebem; a Claude acrescenta `workspace` e monta `allowed_tools`. `_add_server` recusa `workspace` com conta Claude. Nova ação `importFrom` («Trazer da conta») copia servidores sem `scope` `plugin` e plugins da conta escolhida, sem `secret`, `oauth` e `Authorization`, desligados.

**ANTES (`plugins.py`):** um catálogo, `cursor/plugins`, com `source` simples.
**DEPOIS:** catálogo pelo provedor. O Claude lê `anthropics/claude-plugins-official/.claude-plugin/marketplace.json`; `source` pode ser `./caminho`, `github`, `url`, `git-subdir` (instalados por `git` em `plugins/claude/<nome>/`) ou `npm`/`archive`/`command` (recusados).

**ANTES (`editor_settings._skills_public` / `run_skills`):** grupos fixos.
**DEPOIS:** recebem o provedor. Conta Claude troca o grupo Cursor pelo grupo Claude (`~/.claude/skills`). O interruptor `cursorRules` entra em `skills.json`.

**ANTES:** as regras do Cursor só aparecem no Context Usage.
**DEPOIS:** novo `rules.py` puro separa `alwaysApply`, `globs`, `description` e manual; `ClaudePort` põe as primeiras no `append` do preset `claude_code` e lista as outras em `read_rule`.

**ANTES (`runs.py`):** Plan e Construir dependem do modo passado a cada envio; o Claude aprovaria `ExitPlanMode` e seguiria editando.
**DEPOIS:** a porta Claude nega `ExitPlanMode` no Plan; `send` leva `mode` e `model`, e a porta aplica `set_permission_mode`/`set_model` quando mudam; `Runs` chama `port.focus(agent_id)` ao trocar de aba; `_set_model` pula `decide_model` na conta Claude; `/best-of-n` usa a lista do provedor.

**ANTES (`http.py` `/modelos`):** chave do topo; 409 com conta Claude.
**DEPOIS:** chave e lista pela conta em uso; mesma forma de `models_document`.

**ANTES (`commands.py`):** só `.cursor`.
**DEPOIS:** `listed_commands(folder, provider)` acrescenta `.claude/commands` e `~/.claude/commands` na conta Claude.

**ANTES (`scripts/instalar`):** `check_pacote` confere só o `cursor-sdk`; com ele certo, o `pip install` não roda e o `claude-agent-sdk` nunca entraria numa máquina já instalada.
**DEPOIS:** `check_pacote` confere também o `claude-agent-sdk` na versão do `pyproject.toml` e falha sem ele; depois avisa quando falta o binário, sem executá-lo. O rótulo do passo muda junto em `scripts/instalar` e em `installer.py`.

## 3. Arquivos impactados

| Path                                     | Alteração                                                                                                                 |
| ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `pyproject.toml`                         | editar — `claude-agent-sdk` fixado                                                                                        |
| `src/workspace_agent/copy_store.py`      | editar — `provider`, `active_account`, topo só Cursor, `erase` com `claude/<id>/`                                         |
| `src/workspace_agent/claude_keys.py`     | criar — `confirm_claude_key`, `list_claude_models` e `confirm_admin_key` por `urllib`                                     |
| `src/workspace_agent/claude_spend.py`    | criar — `add_spend` puro, `month_of`, leitura e gravação de `claude-spend.json`                                           |
| `src/workspace_agent/claude_cost.py`     | criar — `read_org_cost` com o relatório antigo como reserva                                                               |
| `src/workspace_agent/usage.py`           | sem mudança de código — o `PeriodCache` já aceita outro `read`; nova instância para o gasto da organização                |
| `tests/test_gasto_claude.py`             | criar — gasto das runs, chave Admin e gasto da organização                                                                |
| `src/workspace_agent/editor_settings.py` | editar — adicionar e trocar conta Claude com conferência; Detalhes Claude; Trazer da conta; skills e regras pelo provedor |
| `src/workspace_agent/claude_run.py`      | criar — `ClaudePort` e o mapeamento puro                                                                                  |
| `src/workspace_agent/mcp_servers.py`     | editar — nome `workspace` reservado; mapa do nome do servidor para o nome da ferramenta                                   |
| `src/workspace_agent/plugins.py`         | editar — catálogo Claude, fontes `github`/`url`/`git-subdir`/caminho, `plugins/claude/`                                   |
| `src/workspace_agent/rules.py`           | criar — leitura pura de `.cursor/rules` e `.cursorrules`                                                                  |
| `src/workspace_agent/commands.py`        | editar — comandos `.claude` pelo provedor                                                                                 |
| `src/workspace_agent/worktrees.py`       | sem mudança — recebe a lista já filtrada                                                                                  |
| `scripts/instalar`                       | editar — `check_pacote` com o `claude-agent-sdk`, rótulo do passo e aviso do binário                                      |
| `src/workspace_agent/installer.py`       | editar — rótulo do passo `pacote` igual ao do script                                                                      |
| `src/workspace_agent/ports.py`           | criar — `ProviderPorts`                                                                                                   |
| `src/workspace_agent/runs.py`            | editar — `provider` no pedido, chave pela conta, limite só no Cursor                                                      |
| `src/workspace_agent/http.py`            | editar — modelos pelo provedor                                                                                            |
| `src/workspace_agent/__main__.py`        | editar — montar o roteador                                                                                                |
| `editor-extension/configuracoes.html`    | editar — provedor no formulário, Detalhes Claude                                                                          |
| `editor-extension/chat.html`             | editar — rótulo e Padrão no seletor; sem aviso de limite na conta Claude                                                  |
| `tests/test_contas_claude.py`            | criar — contas e conferência                                                                                              |
| `tests/test_claude_run.py`               | criar — adaptador com SDK falso                                                                                           |
| `tests/test_portas.py`                   | criar — roteador e regras da run                                                                                          |
| `tests/test_mcp_claude.py`               | criar — servidores na run Claude, Trazer da conta, catálogo                                                               |
| `tests/test_skills_regras_claude.py`     | criar — grupos pelo provedor e regras do Cursor                                                                           |
| `tests/test_instalar.py`                 | editar — conferência do `claude-agent-sdk`                                                                                |
| `tests/test_chat_claude.py`              | criar — seletor e limite                                                                                                  |
| `docs/adr/ADR-005-claude-agent-sdk.md`   | editar — de proposto a aceite                                                                                             |

## 4. Testes

SDK falso: um módulo `claude_agent_sdk` falso injetado em `sys.modules` pelo teste, com `ClaudeSDKClient`, `ClaudeAgentOptions` que guarda os argumentos, os tipos de mensagem e as exceções. Sem rede: `open_url` falso na conferência.

| Task | Setup                                                                | Ação                                                           | Esperado                                                                                                                                        |
| ---- | -------------------------------------------------------------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.4  | `pyproject.toml` com `claude-agent-sdk`; instalação falsa            | `test_instalar_confere_claude_agent_sdk`                       | versão conferida; aviso quando falta o binário; binário não executado                                                                           |
| 1.4  | `.venv` com `cursor-sdk` certo e sem `claude-agent-sdk`; `pip` falso | `test_instalar_atualiza_maquina_ja_instalada`                  | passo `pacote` não sai como feito; o `pip install -e .` falso é chamado                                                                         |
| 1.4  | rótulos do script e do runtime                                       | `test_15_3_script_and_runtime_list_the_same_steps` (existente) | continua passando com «workspace-agent, cursor-sdk e claude-agent-sdk no .venv»                                                                 |
| 2.1  | `accounts.json` com conta sem `provider`                             | `test_conta_sem_provedor_e_cursor`                             | provedor `cursor`, chave no topo                                                                                                                |
| 2.1  | conta Claude em uso                                                  | `test_topo_sem_chave_com_conta_claude`                         | topo sem `key`, `read_platform_key` é `None`                                                                                                    |
| 2.1  | Claude em uso, clique na Cursor                                      | `test_volta_para_cursor_copia_chave`                           | topo com a chave do Cursor                                                                                                                      |
| 2.2  | `open_url` com 200 e dois modelos                                    | `test_chave_claude_aceita_grava`                               | conta `provider: claude` em uso, chave fora do documento da aba                                                                                 |
| 2.2  | `open_url` com 401                                                   | `test_chave_claude_recusada_nao_grava`                         | arquivo igual, motivo `rejected`                                                                                                                |
| 2.2  | `open_url` levanta `URLError`                                        | `test_chave_claude_sem_rede_nao_grava`                         | arquivo igual, motivo `offline`                                                                                                                 |
| 2.3  | conta Claude gravada; nova chave 401                                 | `test_trocar_chave_claude_ruim_mantem_antiga`                  | chave antiga                                                                                                                                    |
| 2.3  | conta Claude com `claude/pessoal/` e conversas                       | `test_apagar_conta_claude_remove_dados`                        | conta, conversas e diretório fora; Cursor intacto                                                                                               |
| 2.3  | documento da aba                                                     | `test_aba_conta_sem_login_claude_ai`                           | sem «Claude Code», sem entrada do claude.ai                                                                                                     |
| 2.4  | Detalhes da conta Claude sem `adminKey`                              | `test_detalhes_claude_sem_consumo`                             | gasto das runs, frase e link do Console, «Adicionar chave Admin»; sem plano, percentagem, sessão nem semanal; `usage` e `open_url` não chamados |
| 2.5  | duas respostas de `pessoal` em dezembro (0,10 e 0,25)                | `test_gasto_soma_do_mes`                                       | `claude-spend.json` com 0,35 e `runs` 2; Detalhes «US$ 0,35 (estimativa)»                                                                       |
| 2.5  | conta Claude sem run no mês                                          | `test_gasto_mes_sem_run`                                       | «Nenhuma run Claude neste mês.»                                                                                                                 |
| 2.5  | run do Cursor termina                                                | `test_gasto_run_cursor_nao_grava`                              | `claude-spend.json` igual                                                                                                                       |
| 2.5  | `claude-spend.json` com `pessoal`; Apagar                            | `test_apagar_tira_gasto`                                       | `pessoal` fora do arquivo                                                                                                                       |
| 2.6  | `open_url` falso com 200                                             | `test_chave_admin_aceita`                                      | `adminKey` gravada; Detalhes «Chave Admin gravada», Trocar e Retirar, sem o valor                                                               |
| 2.6  | `open_url` falso com 401 e com 403                                   | `test_chave_comum_no_campo_admin`                              | nada gravado; «Essa chave não é de administrador da organização.»                                                                               |
| 2.6  | `open_url` que levanta `URLError`                                    | `test_chave_admin_sem_rede`                                    | nada gravado; aviso de que não conferiu                                                                                                         |
| 2.6  | conta com `adminKey`; Retirar                                        | `test_retirar_chave_admin`                                     | `key` continua, `adminKey` sai, linha da organização some                                                                                       |
| 2.6  | texto com o valor de `adminKey` para Logs e para o fio               | `test_logs_escondem_chave_admin`                               | valor trocado pela máscara                                                                                                                      |
| 2.7  | resposta com `amount` `"1234"` e `data_refreshed_at`                 | `test_gasto_organizacao_lido`                                  | «US$ 12,34 (antes dos créditos)» e a data                                                                                                       |
| 2.7  | `data` vazio e `data_refreshed_at` nulo                              | `test_gasto_organizacao_sem_dados`                             | «Ainda sem dados do mês na Anthropic.»                                                                                                          |
| 2.7  | duas aberturas de Detalhes em 15 minutos; relógio falso              | `test_gasto_organizacao_cache`                                 | um pedido só                                                                                                                                    |
| 2.7  | resposta de relatório indisponível                                   | `test_gasto_organizacao_relatorio_antigo`                      | segundo pedido a `/v1/organizations/cost_report`                                                                                                |
| 2.7  | `open_url` com 500                                                   | `test_gasto_organizacao_falha`                                 | «Não foi possível ler o gasto da organização.»; Logs sem resposta nem chave                                                                     |
| 2.4  | Detalhes da conta Claude                                             | `test_detalhes_claude_sem_relogar`                             | sem Relogar                                                                                                                                     |
| 3.1  | dois `StreamEvent` de texto e `AssistantMessage` igual               | `test_texto_em_pedacos_nao_repete`                             | texto uma vez                                                                                                                                   |
| 3.1  | `ToolUseBlock` `Read` e `ToolResultBlock` sem erro                   | `test_ferramenta_com_resultado`                                | linha `tool` `Read`, alvo `src/app.py`, concluída                                                                                               |
| 3.1  | `ToolResultBlock` com `is_error`                                     | `test_ferramenta_com_erro`                                     | linha em `error`                                                                                                                                |
| 3.1  | `TodoWrite` e `ExitPlanMode`                                         | `test_plano_e_tarefas`                                         | linha `todos` com duas tarefas e linha `plan`                                                                                                   |
| 3.1  | `ResultMessage` com `is_error`                                       | `test_fim_com_erro`                                            | `status` `error`                                                                                                                                |
| 3.2  | conta Claude, pasta `loja-api`                                       | `test_abre_claude_na_pasta`                                    | `cwd` da pasta, id `claude-…`, porta Cursor não chamada                                                                                         |
| 3.2  | conta Cursor                                                         | `test_conta_cursor_segue_no_cursor`                            | porta Claude não chamada                                                                                                                        |
| 3.2  | abertura                                                             | `test_chave_so_no_env_da_sessao`                               | `env["ANTHROPIC_API_KEY"]` é a chave; `os.environ` sem ela; flags de provedor vazias                                                            |
| 3.2  | abertura, fim e falha                                                | `test_log_e_conversas_sem_chave_claude`                        | Logs e `conversations.json` sem a chave                                                                                                         |
| 3.2  | abertura da conta `pessoal`                                          | `test_config_dir_por_conta`                                    | `CLAUDE_CONFIG_DIR` em `claude/pessoal/`, `0700`, `setting_sources == ["project"]`                                                              |
| 3.2  | processo e run do Cursor                                             | `test_run_cursor_nao_importa_claude`                           | `claude_agent_sdk` fora de `sys.modules`                                                                                                        |
| 3.2  | run em curso, outro texto                                            | `test_direcionar_run_claude`                                   | `query` no mesmo cliente; sem outro cliente                                                                                                     |
| 3.2  | run terminada, outro texto                                           | `test_continuar_run_claude`                                    | mesmo agente, outro id de run                                                                                                                   |
| 3.2  | run em curso, Parar                                                  | `test_parar_run_claude`                                        | `interrupt` chamado, `cancelled`                                                                                                                |
| 3.2  | conversa gravada, processo novo                                      | `test_retomar_sessao_claude`                                   | `resume` com o uuid, prompt só com o texto novo                                                                                                 |
| 3.2  | SDK falso sem a sessão                                               | `test_sessao_claude_perdida`                                   | 404 «O agente salvo não foi encontrado.»                                                                                                        |
| 3.3  | `can_use_tool("AskUserQuestion", …)` e escolha SQLite                | `test_pergunta_claude_escolhe_opcao`                           | pergunta no chat; `updated_input["answers"]` com SQLite                                                                                         |
| 3.3  | pergunta pulada                                                      | `test_pergunta_claude_pulada`                                  | `PermissionResultDeny` sem `interrupt`; run segue                                                                                               |
| 3.4  | `CLINotFoundError` na abertura                                       | `test_binario_ausente_502`                                     | 502; Logs com a frase do Claude Agent                                                                                                           |
| 3.4  | `ProcessError` com `stderr`                                          | `test_falha_subprocesso_sem_stderr_no_log`                     | `error`; Logs sem o `stderr`                                                                                                                    |
| 3.5  | run Claude abre                                                      | `test_prompt_preset_claude_code`                               | `system_prompt` é o preset `claude_code`                                                                                                        |
| 3.5  | `github` ligado e `postgres` desligado na conta Claude               | `test_servidores_ligados_na_run_claude`                        | `mcp_servers` com `workspace` e `github`; `allowed_tools` com os dois prefixos e sem `AskUserQuestion`                                          |
| 3.5  | `jira` ligado na conta Cursor                                        | `test_servidor_de_outra_conta_fora`                            | `jira` fora de `mcp_servers`                                                                                                                    |
| 3.5  | `mcp__meu_servidor__buscar`, servidor `meu.servidor`                 | `test_linha_mostra_nome_do_servidor`                           | ferramenta `buscar`, servidor `meu.servidor`                                                                                                    |
| 3.6  | Plan, `can_use_tool("ExitPlanMode", {plan})`                         | `test_plano_nega_exit_plan_mode`                               | negado sem `interrupt`; cartão do plano; nenhum arquivo mudou                                                                                   |
| 3.6  | plano pronto, Construir                                              | `test_construir_muda_para_accept_edits`                        | `set_permission_mode("acceptEdits")` antes de «Construa o plano.»                                                                               |
| 3.7  | Agente → Plan, envio                                                 | `test_troca_para_plan_antes_do_envio`                          | `set_permission_mode("plan")` antes do `query`                                                                                                  |
| 3.7  | outro modelo, envio                                                  | `test_troca_de_modelo_antes_do_envio`                          | `set_model(id)` antes do `query`; sem chamada quando nada muda                                                                                  |
| 3.8  | A parada, foco em B, envio; volta a A                                | `test_cliente_fora_de_foco_desconecta`                         | A desconectado; volta com `resume`                                                                                                              |
| 3.9  | `ResultMessage` falso com `total_cost_usd` 0,10 e `usage`            | `test_result_entrega_gasto`                                    | `on_spend` com conta, 0,10 e tokens; fio sem custo                                                                                              |
| 3.9  | dois `ResultMessage` acumulados (0,10 e 0,25) na mesma sessão        | `test_result_acumulado_soma_diferenca`                         | `on_spend` recebe 0,10 e 0,15 (só se o spike mostrar acumulado)                                                                                 |
| 3.9  | Parar sem `ResultMessage`                                            | `test_parar_sem_result_nao_soma`                               | `on_spend` não chamado; estado `cancelled`                                                                                                      |
| 3.2  | conta com `adminKey`; abrir run                                      | `test_chave_admin_fora_da_run`                                 | nenhum valor de `env` igual à chave Admin; `os.environ` sem ela                                                                                 |
| 3.2  | abertura                                                             | `test_env_sem_trafego_nao_essencial`                           | `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` é `1`                                                                                                |
| 4.1  | troca da conta Cursor para a Claude                                  | `test_aba_mcp_lista_da_conta_claude`                           | só os da Claude; os do Cursor seguem em `mcp.json`                                                                                              |
| 4.1  | conta Claude, servidor `workspace`                                   | `test_nome_workspace_reservado`                                | nada gravado; aviso de nome reservado                                                                                                           |
| 4.2  | `github` com `oauth` e `secret` na conta Cursor                      | `test_trazer_da_conta_sem_token`                               | cópia desligada, sem `oauth`/`secret`/`Authorization`, estado `login`; origem igual; Logs sem token                                             |
| 4.2  | `postgres` nas duas contas                                           | `test_trazer_nome_repetido`                                    | o da conta em uso não muda; contagem de já existentes                                                                                           |
| 4.2  | plugin `docs` ligado na origem                                       | `test_trazer_plugin`                                           | `docs` desligado na mesma pasta, com os servidores dele                                                                                         |
| 4.3  | conta Claude, índice falso                                           | `test_catalogo_claude`                                         | lista do marketplace oficial da Anthropic                                                                                                       |
| 4.3  | `source` `github`, `git` falso                                       | `test_instala_fonte_github`                                    | `git clone` em `plugins/claude/<nome>/`; skills e servidores do plugin                                                                          |
| 4.3  | `source` `npm`                                                       | `test_fonte_npm_recusada`                                      | nada instalado; aviso na linha                                                                                                                  |
| 4.4  | conta Claude, skills nas cinco origens                               | `test_skills_conta_claude`                                     | grupos Claude, Plugin, Agente e Suas; sem Cursor, na aba e na run                                                                               |
| 4.4  | conta Cursor                                                         | `test_skills_conta_cursor`                                     | grupos de hoje; sem Claude                                                                                                                      |
| 4.5  | `estilo.mdc` com `alwaysApply: true`                                 | `test_regra_sempre_no_append`                                  | texto no `append`; nenhum arquivo novo na pasta                                                                                                 |
| 4.5  | `api.mdc` com `globs: src/api/**`                                    | `test_regra_por_glob_em_read_rule`                             | listada com o glob; `read_rule("api")` devolve o texto                                                                                          |
| 4.5  | regra sem campos                                                     | `test_regra_manual_fora`                                       | fora do `append` e de `read_rule`                                                                                                               |
| 4.5  | interruptor desligado                                                | `test_desligar_regras_do_cursor`                               | `skills.json` com `"cursorRules": false`; run sem regras                                                                                        |
| 4.5  | `AGENTS.md` e `CLAUDE.md` na pasta                                   | `test_agents_md_com_claude_md`                                 | `AGENTS.md` no `append`                                                                                                                         |
| 4.5  | só `AGENTS.md`                                                       | `test_agents_md_sozinho_fora`                                  | `append` sem `AGENTS.md`                                                                                                                        |
| 4.6  | conta Claude, `.claude/commands/revisar.md`                          | `test_comando_claude_da_pasta`                                 | `revisar` no menu; `/revisar` manda o texto do arquivo                                                                                          |
| 4.6  | conta Cursor                                                         | `test_comandos_cursor_como_hoje`                               | menu sem `.claude`                                                                                                                              |
| 5.1  | `conversations.json` com `claude-…` e `agent-…`                      | `test_roteador_pelo_prefixo`                                   | cada envio na porta certa                                                                                                                       |
| 5.2  | run do Cursor em `running`, conta Claude em uso                      | `test_claude_com_cursor_em_curso_409`                          | 409 «Já existe uma run.»; porta Claude não chamada                                                                                              |
| 5.2  | conta Claude, listar modelos e consumo                               | `test_cursor_nao_recebe_chave_claude`                          | nenhum pedido a `api.cursor.com` com a chave                                                                                                    |
| 5.2  | período do Cursor esgotado, conta Claude                             | `test_claude_sem_aviso_de_limite`                              | run abre; sem aviso                                                                                                                             |
| 5.3  | celular autenticado, conversa Claude                                 | `test_celular_lista_conversa_claude`                           | aparece; resposta sem chave                                                                                                                     |
| 5.4  | conta Claude, `/best-of-n`                                           | `test_best_of_n_pelo_provedor`                                 | checkouts com ids Claude, nenhum do Cursor                                                                                                      |
| 6.1  | conta Claude, lista falsa                                            | `test_seletor_lista_claude`                                    | «Claude Agent», Padrão e os modelos; sem Auto e Composer                                                                                        |
| 6.1  | escolha Claude, volta ao Cursor                                      | `test_escolha_modelo_separada`                                 | `model.json` com as duas escolhas                                                                                                               |
| 6.1  | conta Claude, celular `GET /modelos`                                 | `test_modelos_celular_conta_claude`                            | 200, `parameters` vazio, `choice.id` `auto`                                                                                                     |
| 6.1  | conta Claude, escolher modelo                                        | `test_set_model_sem_limite_na_conta_claude`                    | `decide_model` não chamado; não vira Composer                                                                                                   |
| 6.2  | troca para conta Claude                                              | `test_trocar_para_claude_troca_abas`                           | abas da conta Claude; faixa igual                                                                                                               |
| 6.2  | conversa do Cursor, troca para Claude                                | `test_conversa_nao_muda_de_provedor`                           | some das abas Claude; volta no Cursor                                                                                                           |

## 5. Riscos

- `total_cost_usd` acumulado na sessão → `on_spend` recebe a diferença; `test_result_acumulado_soma_diferenca` só entra se o spike confirmar.
- `amount` da API em centavos, como texto → conversão com `Decimal`, sem `float`, testada em `test_gasto_organizacao_lido`.
- Chave Admin em texto livre de erro de rede → `secrets_in` com `adminKey`; `test_logs_escondem_chave_admin`.
- `session_id` não fixável na abertura → ler do `init`/`ResultMessage` e guardar o par (design D5); o teste `test_retomar_sessao_claude` muda só no setup.
- `query()` durante a resposta não direciona → `steer` devolve falso e o chat mostra a recusa; `test_direcionar_run_claude` passa a esperar 422.
- Chave gravada pelo subprocesso em `CLAUDE_CONFIG_DIR` → spike 1.2; se acontecer, Apagar já remove o diretório e o risco entra no ADR-005.
- Instalador mudar só a mensagem e não a conferência → máquina já instalada fica sem `claude-agent-sdk`; `test_instalar_atualiza_maquina_ja_instalada` cobre.
- Binário fora do wheel (sdist ou plataforma sem wheel) → o instalador avisa e a run Claude cai na falha de binário ausente (D13).
- O teste com módulo falso em `sys.modules` vaza para outro teste → fixture que remove o módulo no fim; `test_run_cursor_nao_importa_claude` roda sem ela.

- Índice do marketplace Claude muda de forma → leitura tolerante, campo desconhecido ignorado, linha sem `name` ou `source` descartada.
- `git-subdir` com `path` fora do repositório → mesma conferência de caminho de `plugin_skills` antes de mover a cópia.

- `set_permission_mode`/`set_model` sem efeito entre turnos → spike 1.2; sem efeito, a porta desconecta e retoma com as opções novas, como na D22.

## 6. TBD

- `src/workspace_agent/questions.py` — não lido nesta sessão; formato exato de `parse_items` e `Questions.ask` antes da task 3.3.
- `src/workspace_agent/models.py` e `src/workspace_agent/usage.py` — só a URL e `fetch_models` foram vistos; ler antes das tasks 5.2 e 6.1.
- `src/workspace_agent/domain.py` — `RunLine`, `LocalRun` e `AgentGone` não lidos por inteiro.
- `editor-extension/chat.html` — seletor de modelos, aviso de limite e Context Usage antes da task 6.2.
- Os arquivos de teste atuais (`tests/test_run.py`, `tests/test_chat.py`, `tests/test_configuracoes.py`) — não lidos; conferir se já há um SDK falso reaproveitável.
- Versão do `claude-agent-sdk` — sai do spike 1.2.
- Formato exato do erro «relatório indisponível» da API de uso e custo — conferir na documentação antes da task 2.7; o teste usa a forma lida.
- `editor-extension/configuracoes.html` no Detalhes da conta — não lido por inteiro; antes das tasks 2.4 e 2.6.
- Formato do campo `oauth` gravado por `finish_login` em `mcp.json` — não lido; confirmar antes da task 4.2 o que exatamente não é copiado.
- `editor-extension/configuracoes.html` nas abas MCP e plugins e Skills — não lido; antes das tasks 4.1 a 4.5.
