# Code spec — `run`

Rastreio: RF-003, RF-004, RF-005, RF-006, RF-007, RNF-001, RNF-002, RNF-004 / tasks `1.1` a `3.2`

## 1. Código atual (lido)

- `src/workspace_agent/domain.py` — processo, portão da chave e catálogo de pastas. Sem run, sem SDK e sem socket.
- `src/workspace_agent/keys.py` — grava a chave no arquivo e só traz nome e e-mail para o domínio. Não há leitura da chave para um caso de uso.
- `src/workspace_agent/folders.py` — catálogo em JSON e `directory_exists`.
- `src/workspace_agent/phone.py` — segredo e `accepts`.
- `src/workspace_agent/http.py` — a escuta da casa responde 204 a qualquer caminho autenticado e 401 sem o segredo. O log é método, caminho e status. A página da janela não tem prompt.
- `src/workspace_agent/__main__.py` — sobe as duas escutas, a chave, as pastas e o túnel. `stop` fecha túnel e escutas.
- `src/workspace_agent/sdk_run.py` — ainda não existe.
- `src/workspace_agent/runs.py` — ainda não existe.
- `pyproject.toml` — `dependencies` está vazio. Pytest em extra `test`.
- `tests/test_processo.py` — `test_root_names_process_without_product_fields` lê `GET /` e recusa segredo e chave no corpo. `test_stop_closes_listener` fecha a janela.
- `tests/test_tunel.py` — `test_stop_closes_tunnel_and_both_listeners` fecha o túnel e as duas escutas.
- `tests/test_celular.py` — `GET /` na casa, com segredo, continua 204. O pedido autenticado em outro caminho também.
- `tests/test_run.py` — ainda não existe.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/domain.py`):** há `Process`, `KeyGate` e `Catalog`.
**DEPOIS:** o mesmo arquivo ganha a run, as linhas e o estado. Continua sem importar `cursor_sdk` e sem abrir socket.

**ANTES (`src/workspace_agent/http.py`):** `HomeListener` só confere o segredo.
**DEPOIS:** com o caso de uso ligado, `GET /pastas`, `POST /runs`, `GET /runs/{agentId}/{runId}`, `POST /runs/{agentId}` e `POST /runs/{agentId}/{runId}/cancel`. O resto autenticado segue 204.

**ANTES (`src/workspace_agent/__main__.py`):** `start` não recebe porto de run. `stop` não fecha cliente de SDK.
**DEPOIS:** `start` aceita `run_port`. Sem argumento, o porto real só importa o SDK na primeira run. `stop` fecha esse porto.

**ANTES (`pyproject.toml`):** sem `cursor-sdk`.
**DEPOIS:** dependência `cursor-sdk==1.5.3`, versão lida no PyPI nesta sessão.

## 3. Arquivos impactados

| Path                              | Alteração                                                             |
| --------------------------------- | --------------------------------------------------------------------- |
| `src/workspace_agent/domain.py`   | editar — registro da run e das linhas                                 |
| `src/workspace_agent/runs.py`     | criar — caso de uso, pedido com modelo `auto` e sem nuvem             |
| `src/workspace_agent/sdk_run.py`  | criar — porto real, import tardio, linhas sem argumento de ferramenta |
| `src/workspace_agent/keys.py`     | editar — ler a chave do arquivo só para o caso de uso                 |
| `src/workspace_agent/http.py`     | editar — rotas da casa                                                |
| `src/workspace_agent/__main__.py` | editar — ligar o porto e fechá-lo ao encerrar                         |
| `pyproject.toml`                  | editar — dependência `cursor-sdk`                                     |
| `tests/test_run.py`               | criar — cenários da spec `run`                                        |
| `tests/test_processo.py`          | editar — a raiz não tem campo de prompt                               |
| `tests/test_tunel.py`             | editar — encerrar fecha o cliente do SDK                              |

## 4. Testes

| Task                                                 | Setup                                             | Ação                      | Esperado                                                                                          |
| ---------------------------------------------------- | ------------------------------------------------- | ------------------------- | ------------------------------------------------------------------------------------------------- |
| 1.1 `test_domain_records_run_without_sdk`            | socket bloqueado, porto falso, chave só no pedido | registrar a run           | 201, domínio sem `cursor_sdk`, sem socket e sem a chave no registro                               |
| 1.1 `test_post_runs_without_key`                     | processo sem arquivo de chave, pasta válida       | `POST /runs` com segredo  | 409, a frase da run local, porto não chamado                                                      |
| 1.1 `test_post_runs_blank_prompt`                    | chave gravada e pasta válida                      | prompt vazio              | 400, pede o prompt, porto não chamado                                                             |
| 1.1 `test_post_runs_unknown_folder`                  | chave gravada                                     | nome fora da lista        | 404, frase da lista, lista igual, porto não chamado                                               |
| 1.1 `test_post_runs_missing_directory`               | nome na lista, caminho que não é diretório        | `POST /runs`              | 404, frase de pasta inexistente, porto não chamado                                                |
| 1.2 `test_post_runs_creates_local_agent`             | chave gravada, diretório real                     | `POST /runs`              | 201, ids, `running`, porto com caminho, prompt, `auto` e sem nuvem, corpo sem chave e sem segredo |
| 2.1 `test_get_pastas_lists_folder`                   | uma pasta cadastrada                              | `GET /pastas` com segredo | 200, nome e caminho, corpo sem segredo                                                            |
| 2.2 `test_get_run_lines_and_log`                     | porto emite texto, ferramenta e `finished`        | `GET` da run              | três linhas, a última é `finished`, log sem prompt e sem segredo                                  |
| 2.3 `test_post_follow_up_same_agent`                 | run já terminada                                  | `POST /runs/{agentId}`    | 201, mesmo agente, outra run                                                                      |
| 2.3 `test_post_follow_up_while_running`              | run em `running`                                  | outro prompt              | 409, já existe uma run, envio não chamado                                                         |
| 2.3 `test_cancel_run`                                | run em `running`                                  | cancelar e ler de novo    | 200 `cancelled`, leitura seguinte `cancelled`, abertura segue uma                                 |
| 2.3 `test_follow_up_after_cancel`                    | run cancelada                                     | outro prompt              | 201 e outro id de run                                                                             |
| 2.3 `test_cancel_finished_run`                       | run `finished`                                    | cancelar                  | 409 e a frase de que já não pode ser cancelada                                                    |
| 2.3 `test_post_runs_without_secret`                  | processo no ar                                    | `POST /runs` sem segredo  | 401, porto não chamado                                                                            |
| 3.1 `test_tool_line_omits_arguments`                 | mensagem no formato do SDK, com argumento         | traduzir a linha          | nome e estado, sem o argumento                                                                    |
| 3.2 `test_root_names_process_without_product_fields` | processo no ar                                    | `GET /` na janela         | 200, sem campo de prompt                                                                          |
| 3.2 `test_stop_closes_tunnel_and_both_listeners`     | túnel ligado e porto de run aberto                | encerrar                  | escutas fechadas, túnel fechado, `close` do porto chamado                                         |

## 5. Riscos

- O teste importa o módulo do porto e dispara a coleta sem `cursor-sdk` → o import do pacote fica dentro do método que abre a run.
- A frase de erro do SDK pode repetir a chave → a resposta de falha é fixa e o teste da criação olha o corpo.
- `GET /` na casa, com segredo, hoje é 204 → as rotas novas são caminhos próprios. Esse 204 permanece.

## 6. TBD

- nenhum
