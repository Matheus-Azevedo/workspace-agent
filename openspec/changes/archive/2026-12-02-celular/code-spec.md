# Code spec — `celular`

Rastreio: RF-006, RNF-002, RNF-004 / tasks `1.1` a `3.2`

## 1. Código atual (lido)

- `src/workspace_agent/domain.py` — processo, catálogo e portão da chave. Não abre socket e não guarda segredo.
- `src/workspace_agent/folders.py` — casos de uso das pastas. O arquivo padrão é `~/.local/share/workspace-agent/folders.json`.
- `src/workspace_agent/keys.py` — caso de uso da chave, arquivo `platform-key.json` ao lado das pastas, modo `0600`.
- `src/workspace_agent/http.py` — escuta só em `127.0.0.1`, serve Pastas e Chave, e a aba Celular aponta para `/celular`, que hoje cai no 404. O log do servidor já volta vazio.
- `src/workspace_agent/__main__.py` — `start` carrega pastas e chave, sobe a janela e `stop` fecha essa escuta.
- `src/workspace_agent/window.py` — abre Chrome ou Edge com `--app`. Não entra nesta change.
- `src/workspace_agent/__init__.py` — versão do pacote.
- `tests/test_processo.py` — a janela escuta em `127.0.0.1` e `stop` fecha essa porta. A raiz recusa a palavra `segredo`.
- `tests/test_pastas.py` — sobe o processo com `key_path` em `tmp_path`.
- `tests/test_chave.py` — o mesmo, e monta a chave de teste em tempo de execução, sem constante de segredo.
- `pyproject.toml` — pacote em `src/`, pytest, sem dependência de execução.
- `docs/design/celular.html` — endereço só de leitura, segredo só de leitura, copiar, gerar outro, diálogo e botão ocupado.
- `docs/adr/ADR-002-rede-e-segredo.md` — a casa tem escuta própria e o app autentica com o segredo gerado aqui.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/domain.py`):** o domínio não conhece o celular.

**DEPOIS:** o arquivo permanece sem o segredo e sem socket. O caso de uso novo não entrega o valor ao domínio.

**ANTES (`src/workspace_agent/http.py`):** `GET /celular` responde 404. Não há segunda escuta.

**DEPOIS:** `GET /celular` desenha a página em loopback. `GET /celular?acao=gerar` abre o diálogo. `POST /celular/gerar` troca o segredo. Outra escuta, na casa, responde 401 ou 204 e não devolve HTML.

**ANTES (`src/workspace_agent/__main__.py`):** `start` não carrega segredo de celular e `stop` só fecha a janela.

**DEPOIS:** `start` carrega ou cria `phone-secret.json`, sobe a escuta da casa e recebe o endereço injetável. `stop` fecha as duas escutas. O teste não usa o arquivo real nem a porta `8765`.

## 3. Arquivos impactados

| Path                              | Alteração                                                                 |
| --------------------------------- | ------------------------------------------------------------------------- |
| `src/workspace_agent/phone.py`    | criar — caso de uso, arquivo `0600` e conferência do segredo              |
| `src/workspace_agent/http.py`     | editar — página `/celular` e a escuta da casa                             |
| `src/workspace_agent/__main__.py` | editar — carregar o segredo, subir a casa e fechá-la                      |
| `tests/test_celular.py`           | criar — um teste por cenário novo                                         |
| `tests/test_processo.py`          | editar — subida de teste com arquivo e escuta da casa em `tmp` e loopback |
| `tests/test_pastas.py`            | editar — a mesma subida, para não ler o arquivo real                      |
| `tests/test_chave.py`             | editar — a mesma subida                                                   |

## 4. Testes

| Task                                                        | Setup                       | Ação                    | Esperado                                                                                   |
| ----------------------------------------------------------- | --------------------------- | ----------------------- | ------------------------------------------------------------------------------------------ |
| 1.1 `test_domain_does_not_receive_phone_secret`             | socket do domínio bloqueado | gerar o segredo         | o domínio não recebe o valor e não abre socket                                             |
| 1.1 `test_secret_file_is_user_only`                         | sem arquivo                 | primeira geração        | arquivo em `tmp_path`, modo `0600`                                                         |
| 2.1 `test_home_rejects_missing_secret`                      | escuta da casa no ar        | pedido sem credencial   | 401, frase de pedido recusado, corpo sem o segredo                                         |
| 2.1 `test_home_rejects_wrong_secret`                        | escuta da casa no ar        | outro valor             | 401 e o corpo não contém o valor enviado nem o segredo atual                               |
| 2.1 `test_home_accepts_current_secret`                      | escuta da casa no ar        | segredo atual           | 204 e corpo vazio                                                                          |
| 2.1 `test_home_log_omits_secret`                            | escuta da casa no ar        | pedido com o segredo    | a linha tem método, caminho e status, e não tem o segredo                                  |
| 2.2 `test_get_celular_without_home_says_unavailable`        | bind da casa impossível     | `GET /celular`          | diz que o endereço não está disponível e ainda mostra o segredo                            |
| 2.2 `test_stop_closes_home_listener`                        | as duas escutas no ar       | encerrar                | loopback e a casa deixam de aceitar conexão                                                |
| 3.1 `test_get_celular_creates_readonly_secret`              | sem arquivo                 | `GET /celular`          | 200, campo só de leitura, sem campo editável, e a frase de que não é a chave da plataforma |
| 3.1 `test_get_celular_shows_home_address`                   | escuta da casa no ar        | `GET /celular`          | o corpo mostra o host e a porta dessa escuta                                               |
| 3.2 `test_generate_dialog_keeps_current_secret`             | segredo já gerado           | `GET` com ação de gerar | a página pergunta e o valor atual continua aceito na casa                                  |
| 3.2 `test_cancel_generate_keeps_secret`                     | diálogo aberto              | cancelar                | o segredo mostrado é o mesmo                                                               |
| 3.2 `test_confirm_generate_replaces_secret_and_keeps_files` | pastas e chave gravadas     | confirmar gerar outro   | segredo novo, o anterior recebe 401, e os dois arquivos continuam iguais                   |
| 3.2 `test_generate_button_is_marked_busy_on_submit`         | processo no ar              | `GET /celular`          | o documento marca o botão de gerar como ocupado e desabilitado no envio                    |
| existente `test_listen_address_is_loopback`                 | subida de teste             | ler o host da janela    | continua `127.0.0.1`                                                                       |

## 5. Riscos

- O segredo ir para o log ou para a escuta da casa → o teste olha a linha e o corpo 401.
- O pytest ler `phone-secret.json` do usuário ou ocupar a porta `8765` → a subida de teste recebe caminho em `tmp_path` e bind em `127.0.0.1` com porta efêmera.
- A página de Pastas passar a conter a palavra `segredo` → `test_root_names_process_without_product_fields` continua valendo e a página de Pastas não muda esse texto.
- A chave de plataforma entrar na resposta da casa → o 204 vai de corpo vazio.

## 6. TBD

- Nenhum. Os caminhos acima foram lidos nesta sessão.
