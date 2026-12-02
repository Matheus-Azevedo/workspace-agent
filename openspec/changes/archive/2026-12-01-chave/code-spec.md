# Code spec — `chave`

Rastreio: RF-007, RNF-001, RNF-004 / tasks `1.1` a `4.2`

## 1. Código atual (lido)

- `src/workspace_agent/domain.py` — processo no ar ou parado, e o catálogo de pastas. Não há chave.
- `src/workspace_agent/folders.py` — casos de uso das pastas e o arquivo `folders.json` fora do repositório.
- `src/workspace_agent/http.py` — escuta em `127.0.0.1`, serve Pastas e devolve 404 em `/chave`.
- `src/workspace_agent/__main__.py` — sobe pastas, escuta e janela. Não carrega chave.
- `src/workspace_agent/window.py` — abre Chrome ou Edge com `--app`. Não entra nesta change.
- `src/workspace_agent/__init__.py` — versão do pacote.
- `tests/test_processo.py` — subida, raiz e janela. A raiz já cita a aba Chave e recusa `password` nesse corpo.
- `tests/test_pastas.py` — cadastro e retirada, com cliente HTTP em `127.0.0.1`.
- `pyproject.toml` — pacote em `src/`, pytest, sem dependência de execução.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/domain.py`):** o domínio só conhece o processo e as pastas.

**DEPOIS:** o domínio também guarda se há chave, o nome visível e o e-mail visível, e recusa o começo de uma run local quando não há registro. O segredo não entra nesse módulo.

**ANTES (`src/workspace_agent/http.py`):** `GET /chave` cai no 404. O log do servidor já está vazio.

**DEPOIS:** `GET /chave` desenha a página. `POST /chave` grava ou troca. `POST /chave/apagar` remove. A resposta não inclui a chave enviada.

**ANTES (`src/workspace_agent/__main__.py`):** `start` carrega só o catálogo de pastas.

**DEPOIS:** `start` também carrega a chave de um arquivo ao lado de `folders.json` e recebe o confirmador. O padrão de produção fala com a conta. O teste injeta outro.

## 3. Arquivos impactados

| Path                              | Alteração                                                      |
| --------------------------------- | -------------------------------------------------------------- |
| `src/workspace_agent/domain.py`   | editar — registro da chave sem segredo e o portão da run local |
| `src/workspace_agent/keys.py`     | criar — caso de uso, arquivo `0600` e confirmador `GET /v1/me` |
| `src/workspace_agent/http.py`     | editar — página `/chave` e os dois POST                        |
| `src/workspace_agent/__main__.py` | editar — carregar a chave e o confirmador                      |
| `tests/test_chave.py`             | criar — um teste por cenário da spec                           |
| `tests/test_processo.py`          | editar — a subida de teste não lê o arquivo real da chave      |
| `tests/test_pastas.py`            | editar — a subida de teste não lê o arquivo real da chave      |

## 4. Testes

| Task                                                      | Setup                                                        | Ação                 | Esperado                                                                                |
| --------------------------------------------------------- | ------------------------------------------------------------ | -------------------- | --------------------------------------------------------------------------------------- |
| 1.1 `test_domain_refuses_local_run_without_key`           | domínio sem registro e socket bloqueado                      | consultar o portão   | run local recusada, sem socket                                                          |
| 1.1 `test_domain_allows_local_run_when_key_is_registered` | domínio com nome registrado                                  | consultar o portão   | a falta de chave já não recusa                                                          |
| 2.1 `test_save_calls_confirm_before_remembering`          | confirmador que aceita                                       | gravar               | nome e e-mail no domínio, segredo fora dele                                             |
| 2.1 `test_rejected_confirm_does_not_store`                | confirmador `401`                                            | gravar               | domínio continua vazio                                                                  |
| 2.1 `test_forbidden_confirm_does_not_store`               | confirmador `403`                                            | gravar               | domínio continua vazio                                                                  |
| 2.1 `test_offline_confirm_keeps_previous`                 | chave já gravada e confirmador sem rede                      | trocar               | nome anterior continua                                                                  |
| 2.1 `test_replace_keeps_old_until_accept`                 | chave gravada e confirmador que recusa, depois um que aceita | trocar duas vezes    | a primeira troca não muda; a segunda substitui o nome                                   |
| 2.1 `test_delete_forgets_key`                             | chave gravada                                                | apagar               | portão volta a recusar a run local                                                      |
| 2.2 `test_file_is_user_only_and_outside_repo`             | confirmador que aceita                                       | gravar no `tmp_path` | arquivo modo `0600` e fora de `src/`                                                    |
| 2.2 `test_environment_variable_is_ignored`                | `CURSOR_API_KEY` no ambiente, sem arquivo                    | ler a página         | continua sem chave e o valor não aparece                                                |
| 3.1 `test_account_maps_status`                            | abridor falso, sem rede                                      | confirmar            | `200` vira nome e e-mail; `401`, `403` e erro de rede mapeiam; `200` sem nome não grava |
| 4.1 `test_get_chave_without_key`                          | processo no ar                                               | `GET /chave`         | 200, validar e gravar, e a frase de que a run local não começa                          |
| 4.2 `test_post_chave_accepted_hides_secret`               | confirmador `200` com nome e e-mail                          | `POST /chave`        | página mostra nome e e-mail e não devolve a chave                                       |
| 4.2 `test_post_chave_accepted_without_email`              | confirmador `200` sem e-mail                                 | `POST /chave`        | mostra o nome e não inventa e-mail                                                      |
| 4.2 `test_post_empty_does_not_confirm`                    | confirmador que falha se for chamado                         | `POST` vazio         | conta não é chamada                                                                     |
| 4.2 `test_post_rejected_says_key_does_not_serve`          | confirmador `401`                                            | `POST /chave`        | "Essa chave não serve." e nada gravado                                                  |
| 4.2 `test_post_forbidden_says_no_permission`              | confirmador `403`                                            | `POST /chave`        | "Essa chave não tem permissão para agentes."                                            |
| 4.2 `test_post_offline_keeps_previous_key`                | chave gravada e confirmador sem rede                         | `POST /chave`        | nome anterior continua e a página fala de rede                                          |
| 4.2 `test_replace_accepted`                               | chave gravada e conta aceita a nova                          | diálogo e `POST`     | a página mostra o nome novo                                                             |
| 4.2 `test_replace_rejected_keeps_old`                     | chave gravada e conta recusa a nova                          | `POST`               | o nome anterior continua                                                                |
| 4.2 `test_delete_returns_to_empty`                        | chave gravada                                                | confirmar apagar     | página sem chave e run local recusada                                                   |

## 5. Riscos

- A chave ir para o HTML ou para o log → o teste compara a resposta com o valor enviado e o log do servidor continua vazio.
- O teste ler o arquivo real do usuário → a subida de teste recebe um caminho em `tmp_path`.
- A confirmação sair da máquina no pytest → o confirmador injetado substitui o cliente HTTP.

## 6. TBD

- Nenhum. Os caminhos acima foram lidos nesta sessão.
