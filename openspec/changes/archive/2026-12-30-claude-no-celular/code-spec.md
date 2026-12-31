# Code spec — `claude-no-celular`

Rastreio: ADR-011 / tasks `2.1` a `2.6`

## 1. Código atual (lido)

- `src/workspace_agent/claude/extension_runs.py` — responde ao celular só com leitura; toda escrita é `409`
- `src/workspace_agent/claude/extension_sessions.py` — lê as sessões e diz quais têm processo no ar
- `src/workspace_agent/space/http.py`, `machine/guide.py` — rotas do celular no runtime e no guia
- `src/workspace_agent/core/copy_store.py` — grava as configurações da janela

## 2. ANTES / DEPOIS

**ANTES (`extension_runs.py`):** `create`, `send`, `cancel` e `answer_question` recusam.
**DEPOIS:** `ExtensionPhone` herda a leitura e, com a função ligada, entrega o pedido à ponte ou a um processo próprio. Desligada, vale a recusa de antes.

**ANTES (`copy_store.py`):** as configurações só somam chaves.
**DEPOIS:** `claudeCode.claudeProcessWrapper` entra com a função ligada e sai quando ela é desligada, se foi este programa que a pôs.

## 3. Arquivos impactados

| Path                                                        | Alteração                                                         |
| ----------------------------------------------------------- | ----------------------------------------------------------------- |
| `src/workspace_agent/claude/bridge.py`                      | criar — a ponte e o estado de uma conversa                        |
| `src/workspace_agent/claude/launcher.py`                    | criar — o lançador que a extensão chama                           |
| `src/workspace_agent/claude/phone_process.py`               | criar — o Claude aberto pelo runtime                              |
| `src/workspace_agent/claude/phone_runs.py`                  | criar — quem recebe cada pedido do celular                        |
| `src/workspace_agent/claude/permission.py`                  | criar — pedido e pergunta em texto para o celular                 |
| `src/workspace_agent/core/claude_env.py`                    | criar — o que sai do ambiente herdado                             |
| `src/workspace_agent/space/http.py`, `machine/guide.py`     | editar — rota `/runs/{agentId}/permissao`, `canSend`, interruptor |
| `src/workspace_agent/network/api_log.py`, `api_contract.py` | editar — rotas em Logs e os códigos novos                         |
| `editor-extension/telas/inicio/`                            | editar — cartão e confirmação                                     |
| `tests/test_claude_no_celular.py`, `claude_de_mentira.py`   | criar — um teste por cenário                                      |

## 4. Testes

| Task | Setup                           | Ação                           | Esperado                                         |
| ---- | ------------------------------- | ------------------------------ | ------------------------------------------------ |
| 2.1  | ponte com o Claude de mentira   | celular envia, responde e para | a janela recebe tudo, e o socket é `0600`        |
| 2.2  | conversa fechada ou nova        | celular envia                  | um processo por vez, que lembra do que foi dito  |
| 2.3  | conversa em outro processo      | celular envia                  | `409`, sem segundo processo                      |
| 2.4  | permissão ou pergunta esperando | celular e janela respondem     | vale a primeira; a segunda recebe `409`          |
| 2.5  | função desligada                | celular envia                  | `409` de só leitura, e a janela abre sem a ponte |

## 5. Riscos

- O Claude sobreviver à ponte ou ao runtime → `PR_SET_PDEATHSIG`, aberto pela thread que lê até o fim
- Socket de ponte morta → apagado quando o processo dono já não existe

## 6. TBD

- A resposta da Anthropic (tarefa 3.4)
