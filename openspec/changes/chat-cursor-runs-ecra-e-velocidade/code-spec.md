# Code spec — `chat-cursor-runs-ecra-e-velocidade`

Rastreio: RF-003, RF-004, RF-005, RNF-001, RNF-004 / tasks `1.*`–`5.*`

## 1. Código atual (lido)

- `src/workspace_agent/mcp_servers.py` — `run_config` (L71–89) monta stdio só com `env` do item; `probe_stdio` (L134–142) faz `{**os.environ, **env}`; `probe` chama `run_config` depois `probe_stdio` com esse `env`.
- `src/workspace_agent/runs.py` — `create` (L311–312) devolve 409 «Já existe uma run.» se `board.any_running()`; `_steer` (L643–646) devolve o mesmo 409 se a porta não tem `steer`.
- `src/workspace_agent/sdk_run.py` — `SdkPort` com `_lanes`, `_current` (L191–196); `_ensure_slot` / `_launch` (L309–365) setam `_current`; `_client()` (L347–353) lê `_current`; `_open`/`_resume` usam `_client()`; bridge reutilizada se o slot já está em `_lanes`.
- `src/workspace_agent/domain.py` — `any_running()` (L205) existe e é usado por `create`.
- `editor-extension/chat.html` — temas: `--link`/`--cite` Dark `#4c9df3`, Light `#1a73e8`, padrão `#3794ff`/`#569cd6`; `.user .slash-cmd` (L234–237) só cor de link; `.md a, .cite` (L570–573) usam `--cite` com sublinhado padrão; `slashNoPedido` (L1786–1787) devolve `null` se `agenteTrabalhando`.
- `src/workspace_agent/chat.py` — `_user_html` marca `/comando` com `span.slash-cmd`.
- `docs/design/editor.html` — `.md a, .cite` em `#569cd6` (L734–737); sem chip `.slash-cmd`.
- `openspec/specs/run/spec.md` — requisito «Run ocupada» exige 409 na segunda run (L122–141).
- `tests/test_chat.py` — `test_second_agent_is_refused_while_a_run_is_going` (L522–548) espera 409 e um `open`; `test_user_slash_commands_are_marked_like_links` (L144–147) descreve comando como link.
- `src/workspace_agent/http.py` — `CHAT_WAIT = 10.0` no long-poll do chat.

## 2. ANTES / DEPOIS

**ANTES (`mcp_servers.py` `run_config`):** stdio `env = {}` ou só o mapa gravado no servidor.
**DEPOIS:** `session_env()` com `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `PATH` (só se presentes); `run_config` parte desse mapa e aplica o `env` do item por cima. `probe`/`probe_stdio` recebem o mesmo mapa efectivo (via `run_config`). Sem gravar em `mcp.json`, sem logar env.

**ANTES (`runs.py` `create`):** `if self.board.any_running(): return 409 «Já existe uma run.»`
**DEPOIS:** sem essa checagem; segunda `create` chama `port.open` e responde 201. `_steer` sem método `steer` responde 422 `REFUSED` (mensagem não entrou), não 409 de run ocupada.

**ANTES (`sdk_run.py`):** `_open`/`_resume` usam `_client()` via `_current` global.
**DEPOIS:** cada `open`/`resume` passa o slot `(account, cwd)` ao cliente desse lane; `agent_id` guarda o slot. Bridge do slot vivo continua reutilizada (`_lanes` já faz isso).

**ANTES (`chat.html`):** `.slash-cmd` = cor de link; links com underline padrão; `slashNoPedido` bloqueia com `agenteTrabalhando`.
**DEPOIS:** chip amarelo Cursor (`--slash-bg` / `--slash-fg`, radius 6px, padding 1px 4px, cursor pointer); links `textLink` Dark `#8FBFFF` / Light `#085AB2`, `text-decoration: none`, hover underline + active; `slashNoPedido` não bloqueia só porque outra (ou a mesma) run trabalha — o menu segue o compositor da aba em foco (estado `working` já é do documento focado). Remover o gate `agenteTrabalhando` de `slashNoPedido`.

**ANTES (`docs/design/editor.html`):** link `#569cd6`; sem chip.
**DEPOIS:** iguais ao `chat.html` (chip + links).

**ANTES (spec principal `run` «Run ocupada»):** `POST /runs` com outra run → 409.
**DEPOIS:** requisito actualizado: várias runs; steer na mesma conversa; Parar só a foco; cliente por agente.

**ANTES (teste segunda run):** 409 e `len(port.opened) == 1`.
**DEPOIS:** 201 e dois agentes abertos. Teste do slash renomeado / expectativa de chip, não «like links».

**Velocidade:** bridge por slot já reutiliza; env de sessão evita falha MCP; cliente por slot evita troca. Medição manual Cursor vs cópia fica na entrega (não inventar atalho). Sem mudança de `CHAT_WAIT` sem evidência.

## 3. Arquivos impactados

| Path                                                                                        | Alteração                                               |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| `src/workspace_agent/mcp_servers.py`                                                        | editar — `session_env` + merge em `run_config`          |
| `src/workspace_agent/runs.py`                                                               | editar — tirar 409 `any_running`; fallback steer → 422  |
| `src/workspace_agent/sdk_run.py`                                                            | editar — cliente por slot do pedido/agente              |
| `editor-extension/chat.html`                                                                | editar — chip, links, slashNoPedido                     |
| `docs/design/editor.html`                                                                   | editar — chip e links                                   |
| `src/workspace_agent/chat.py`                                                               | sem mudança de marcação (já `slash-cmd`); só se preciso |
| `openspec/specs/run/spec.md`                                                                | editar — várias runs; MCP sessão                        |
| `openspec/specs/chat-do-editor/spec.md`                                                     | editar — segunda aba, chip, links                       |
| `tests/test_chat.py`                                                                        | editar — segunda run 201; nome do teste slash           |
| `tests/test_mcp_session_env.py` ou em `test_configuracoes.py`                               | criar/editar — merge de sessão sem rede                 |
| `docs/01-visao-e-escopo.md`, `docs/CONVENCOES-APP.md`, `docs/design/README.md`, `README.md` | editar — o que o código passou a fazer                  |

## 4. Testes

| Task | Setup                                                                                                    | Ação                              | Esperado                                                                         |
| ---- | -------------------------------------------------------------------------------------------------------- | --------------------------------- | -------------------------------------------------------------------------------- |
| 1.2  | `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0`, `XAUTHORITY=/tmp/x` no environ do teste; item stdio sem `env` | `run_config(item)`                | inclui esses três nomes                                                          |
| 1.2b | mesmo + item `env={"DISPLAY": ":1"}`                                                                     | `run_config`                      | `DISPLAY=:1`; `WAYLAND_DISPLAY` ainda `wayland-0`                                |
| 2.4  | run já `running` via `POST /runs`                                                                        | segundo `POST /runs` outra prompt | 201; `len(port.opened)==2`                                                       |
| 2.4b | conversa `running`                                                                                       | envio na mesma → steer            | 200; sem novo `open`                                                             |
| 3.3  | linha user com `/todos`                                                                                  | `thread_view` / HTML              | `class="slash-cmd"`; CSS de chip no `CHAT_HTML` (não cor de link só)             |
| 3.3b | `CHAT_HTML`                                                                                              | assert links                      | `text-decoration: none` em `.md a`; hover underline; cores `#8FBFFF` / `#085AB2` |

## 5. Riscos

- Conta/SDK limita concorrência → UI mostra recusa real; sem teto inventado.
- `_call` serializa no loop único → duas opens sequenciais no loop, OK; cliente por slot evita `_current` errado entre calls.
- `PATH` da sessão no MCP → alinhado ao processo da janela; necessário para o ecrã e para o node do nvm se estiver no PATH do processo.

## 6. TBD

- nenhum que bloqueie apply: paths e comportamentos confirmados na leitura acima.
- Números de velocidade Cursor vs cópia: só medição manual pós-apply (fora do pytest).
