# Code spec — `claude-na-run`

Rastreio: RF-003, RF-004, RF-005, RF-007, RNF-001, RNF-004 / tasks 1.1 a 6.1

## 1. Código atual (lido)

- `src/workspace_agent/sdk_run.py` — `SdkPort`: laço `asyncio` numa thread, import do `cursor-sdk` dentro dos métodos, ponte por par conta e pasta, `open`/`send`/`resume`/`live`/`steer`/`pull`/`cancel`/`close`, inbox por run, `lines_from_message` e `lines_from_delta` puras, ferramentas do processo `read_skill` e `ask_question`.
- `src/workspace_agent/runs.py` — `RunRequest` (`api_key`, `cwd`, `prompt`, `model`, `account`, `agent_id`, `mode`), `Runs.create` com 409 para run em curso e para falta de chave, `_continue` que escolhe `resume` quando `live` é falso, `_steer` com 422, `_prepare_model` com `decide_model` e o Composer, `_sdk_mode` que só distingue Plan, `restore` de `conversations.json`.
- `src/workspace_agent/copy_store.py` — `read_accounts`, `write_accounts` (cópia da chave da conta em uso no topo, `0600` quando há chave), `put_account`, `sign_out`, `erase` (perfil, conversas, MCP e tokens), `read_conversations` e a gravação do fio sem `key`/`secret`/`token`.
- `src/workspace_agent/keys.py` — `read_platform_key` lê a chave do topo; `confirm_account` confere em `https://api.cursor.com/v1/me` por `urllib` com `open_url` injetável.
- `src/workspace_agent/editor_settings.py` — `_public_accounts`, `_detail` (consumo, link `DASHBOARD`, Trocar e Apagar), `_activate`, `_add` (grava sem conferir), `_set_key`, `key_of`, `servers_for_run`, `run_skills`, `read_skill`.
- `src/workspace_agent/http.py` — `_read_models` e `_save_models` usam `read_key` e `list_models`; `_CHAT_SCOPE_ACTIONS` faz o chat recarregar em `activate`, `addAccount`, `signOut` e `erase`.
- `src/workspace_agent/__main__.py` — `start` monta `Runs` com `read_platform_key`, `SdkPort()` e `read_account = existing_active_id`; liga `questions`, `servers_for`, `skills_for` e `read_skill` quando a porta é `SdkPort`.
- `editor-extension/configuracoes.html` — o formulário de conta manda `addAccount` com `id`, `name`, `email` e `key`; Trocar manda `replaceKey`.
- `editor-extension/extension.js` — avisa o chat (`switching`/`reload`) nas ações de escopo.
- `pyproject.toml` — dependência única `cursor-sdk==1.5.3`; Python `>=3.11`.

## 2. ANTES / DEPOIS

**ANTES (`copy_store.py`):** conta sem provedor; o topo de `accounts.json` copia a chave de qualquer conta em uso.
**DEPOIS:** cada conta tem `provider`, ausente lido como `cursor`. O topo só copia a chave quando a conta em uso é `cursor`. Novo `active_account(path)` devolve id, provedor e chave. `erase` também remove `claude/<id>/`.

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

**`chat.html`:** `TBD` — só o trecho de troca de conta foi lido (`accountSwitch`, `contaAtual`). O seletor de modelos e o aviso de limite precisam ser lidos antes da task 5.2.

## 3. Arquivos impactados

| Path                                     | Alteração                                                                                   |
| ---------------------------------------- | ------------------------------------------------------------------------------------------- |
| `pyproject.toml`                         | editar — `claude-agent-sdk` fixado                                                          |
| `src/workspace_agent/copy_store.py`      | editar — `provider`, `active_account`, topo só Cursor, `erase` com `claude/<id>/`           |
| `src/workspace_agent/claude_keys.py`     | criar — `confirm_claude_key` e `list_claude_models` por `urllib`                            |
| `src/workspace_agent/editor_settings.py` | editar — adicionar e trocar conta Claude com conferência; Detalhes Claude; frase da aba MCP |
| `src/workspace_agent/claude_run.py`      | criar — `ClaudePort` e o mapeamento puro                                                    |
| `src/workspace_agent/ports.py`           | criar — `ProviderPorts`                                                                     |
| `src/workspace_agent/runs.py`            | editar — `provider` no pedido, chave pela conta, limite só no Cursor                        |
| `src/workspace_agent/http.py`            | editar — modelos pelo provedor                                                              |
| `src/workspace_agent/__main__.py`        | editar — montar o roteador                                                                  |
| `editor-extension/configuracoes.html`    | editar — provedor no formulário, Detalhes Claude                                            |
| `editor-extension/chat.html`             | editar — rótulo e Padrão no seletor; sem aviso de limite na conta Claude                    |
| `tests/test_contas_claude.py`            | criar — contas e conferência                                                                |
| `tests/test_claude_run.py`               | criar — adaptador com SDK falso                                                             |
| `tests/test_portas.py`                   | criar — roteador e regras da run                                                            |
| `tests/test_chat_claude.py`              | criar — seletor e limite                                                                    |
| `docs/adr/ADR-005-claude-agent-sdk.md`   | editar — de proposto a aceite                                                               |

## 4. Testes

SDK falso: um módulo `claude_agent_sdk` falso injetado em `sys.modules` pelo teste, com `ClaudeSDKClient`, `ClaudeAgentOptions` que guarda os argumentos, os tipos de mensagem e as exceções. Sem rede: `open_url` falso na conferência.

| Task | Setup                                                  | Ação                                          | Esperado                                                                             |
| ---- | ------------------------------------------------------ | --------------------------------------------- | ------------------------------------------------------------------------------------ |
| 2.1  | `accounts.json` com conta sem `provider`               | `test_conta_sem_provedor_e_cursor`            | provedor `cursor`, chave no topo                                                     |
| 2.1  | conta Claude em uso                                    | `test_topo_sem_chave_com_conta_claude`        | topo sem `key`, `read_platform_key` é `None`                                         |
| 2.1  | Claude em uso, clique na Cursor                        | `test_volta_para_cursor_copia_chave`          | topo com a chave do Cursor                                                           |
| 2.2  | `open_url` com 200 e dois modelos                      | `test_chave_claude_aceita_grava`              | conta `provider: claude` em uso, chave fora do documento da aba                      |
| 2.2  | `open_url` com 401                                     | `test_chave_claude_recusada_nao_grava`        | arquivo igual, motivo `rejected`                                                     |
| 2.2  | `open_url` levanta `URLError`                          | `test_chave_claude_sem_rede_nao_grava`        | arquivo igual, motivo `offline`                                                      |
| 2.3  | conta Claude gravada; nova chave 401                   | `test_trocar_chave_claude_ruim_mantem_antiga` | chave antiga                                                                         |
| 2.3  | conta Claude com `claude/pessoal/` e conversas         | `test_apagar_conta_claude_remove_dados`       | conta, conversas e diretório fora; Cursor intacto                                    |
| 2.3  | documento da aba                                       | `test_aba_conta_sem_login_claude_ai`          | sem «Claude Code», sem entrada do claude.ai                                          |
| 2.4  | Detalhes da conta Claude                               | `test_detalhes_claude_sem_consumo`            | frase e link do Console; sem plano e percentagens; `usage` não chamado               |
| 2.4  | conta Claude em uso                                    | `test_aba_mcp_frase_conta_claude`             | frase presente                                                                       |
| 3.1  | dois `StreamEvent` de texto e `AssistantMessage` igual | `test_texto_em_pedacos_nao_repete`            | texto uma vez                                                                        |
| 3.1  | `ToolUseBlock` `Read` e `ToolResultBlock` sem erro     | `test_ferramenta_com_resultado`               | linha `tool` `Read`, alvo `src/app.py`, concluída                                    |
| 3.1  | `ToolResultBlock` com `is_error`                       | `test_ferramenta_com_erro`                    | linha em `error`                                                                     |
| 3.1  | `TodoWrite` e `ExitPlanMode`                           | `test_plano_e_tarefas`                        | linha `todos` com duas tarefas e linha `plan`                                        |
| 3.1  | `ResultMessage` com `is_error`                         | `test_fim_com_erro`                           | `status` `error`                                                                     |
| 3.2  | conta Claude, pasta `loja-api`                         | `test_abre_claude_na_pasta`                   | `cwd` da pasta, id `claude-…`, porta Cursor não chamada                              |
| 3.2  | conta Cursor                                           | `test_conta_cursor_segue_no_cursor`           | porta Claude não chamada                                                             |
| 3.2  | abertura                                               | `test_chave_so_no_env_da_sessao`              | `env["ANTHROPIC_API_KEY"]` é a chave; `os.environ` sem ela; flags de provedor vazias |
| 3.2  | abertura, fim e falha                                  | `test_log_e_conversas_sem_chave_claude`       | Logs e `conversations.json` sem a chave                                              |
| 3.2  | abertura da conta `pessoal`                            | `test_config_dir_por_conta`                   | `CLAUDE_CONFIG_DIR` em `claude/pessoal/`, `0700`, `setting_sources == ["project"]`   |
| 3.2  | processo e run do Cursor                               | `test_run_cursor_nao_importa_claude`          | `claude_agent_sdk` fora de `sys.modules`                                             |
| 3.2  | run em curso, outro texto                              | `test_direcionar_run_claude`                  | `query` no mesmo cliente; sem outro cliente                                          |
| 3.2  | run terminada, outro texto                             | `test_continuar_run_claude`                   | mesmo agente, outro id de run                                                        |
| 3.2  | run em curso, Parar                                    | `test_parar_run_claude`                       | `interrupt` chamado, `cancelled`                                                     |
| 3.2  | conversa gravada, processo novo                        | `test_retomar_sessao_claude`                  | `resume` com o uuid, prompt só com o texto novo                                      |
| 3.2  | SDK falso sem a sessão                                 | `test_sessao_claude_perdida`                  | 404 «O agente salvo não foi encontrado.»                                             |
| 3.3  | `can_use_tool("AskUserQuestion", …)` e escolha SQLite  | `test_pergunta_claude_escolhe_opcao`          | pergunta no chat; `updated_input["answers"]` com SQLite                              |
| 3.3  | pergunta pulada                                        | `test_pergunta_claude_pulada`                 | `PermissionResultDeny` sem `interrupt`; run segue                                    |
| 3.4  | `CLINotFoundError` na abertura                         | `test_binario_ausente_502`                    | 502; Logs com a frase do Claude Agent                                                |
| 3.4  | `ProcessError` com `stderr`                            | `test_falha_subprocesso_sem_stderr_no_log`    | `error`; Logs sem o `stderr`                                                         |
| 4.1  | `conversations.json` com `claude-…` e `agent-…`        | `test_roteador_pelo_prefixo`                  | cada envio na porta certa                                                            |
| 4.2  | run do Cursor em `running`, conta Claude em uso        | `test_claude_com_cursor_em_curso_409`         | 409 «Já existe uma run.»; porta Claude não chamada                                   |
| 4.2  | conta Claude, listar modelos e consumo                 | `test_cursor_nao_recebe_chave_claude`         | nenhum pedido a `api.cursor.com` com a chave                                         |
| 4.2  | período do Cursor esgotado, conta Claude               | `test_claude_sem_aviso_de_limite`             | run abre; sem aviso                                                                  |
| 4.3  | celular autenticado, conversa Claude                   | `test_celular_lista_conversa_claude`          | aparece; resposta sem chave                                                          |
| 5.1  | conta Claude, lista falsa                              | `test_seletor_lista_claude`                   | «Claude Agent», Padrão e os modelos; sem Auto e Composer                             |
| 5.1  | escolha Claude, volta ao Cursor                        | `test_escolha_modelo_separada`                | `model.json` com as duas escolhas                                                    |
| 5.2  | troca para conta Claude                                | `test_trocar_para_claude_troca_abas`          | abas da conta Claude; faixa igual                                                    |
| 5.2  | conversa do Cursor, troca para Claude                  | `test_conversa_nao_muda_de_provedor`          | some das abas Claude; volta no Cursor                                                |

## 5. Riscos

- `session_id` não fixável na abertura → ler do `init`/`ResultMessage` e guardar o par (design D5); o teste `test_retomar_sessao_claude` muda só no setup.
- `query()` durante a resposta não direciona → `steer` devolve falso e o chat mostra a recusa; `test_direcionar_run_claude` passa a esperar 422.
- Chave gravada pelo subprocesso em `CLAUDE_CONFIG_DIR` → spike 1.2; se acontecer, Apagar já remove o diretório e o risco entra no ADR-005.
- O teste com módulo falso em `sys.modules` vaza para outro teste → fixture que remove o módulo no fim; `test_run_cursor_nao_importa_claude` roda sem ela.

## 6. TBD

- `src/workspace_agent/questions.py` — não lido nesta sessão; formato exato de `parse_items` e `Questions.ask` antes da task 3.3.
- `src/workspace_agent/models.py` e `src/workspace_agent/usage.py` — só a URL e `fetch_models` foram vistos; ler antes das tasks 4.2 e 5.1.
- `src/workspace_agent/domain.py` — `RunLine`, `LocalRun` e `AgentGone` não lidos por inteiro.
- `editor-extension/chat.html` — seletor de modelos, aviso de limite e Context Usage antes da task 5.2.
- Os arquivos de teste atuais (`tests/test_run.py`, `tests/test_chat.py`, `tests/test_configuracoes.py`) — não lidos; conferir se já há um SDK falso reaproveitável.
- Versão do `claude-agent-sdk` — sai do spike 1.2.
