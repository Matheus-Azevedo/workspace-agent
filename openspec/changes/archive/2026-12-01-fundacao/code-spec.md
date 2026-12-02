# Code spec — `fundacao`

Rastreio: RF-001 / tasks `1.1` a `3.2`

## 1. Código atual (lido)

- `src/` — não existe
- `tests/` — não existe
- `pyproject.toml` — não existe

## 2. ANTES / DEPOIS

**ANTES (`src/`, `tests/`, `pyproject.toml`):** nenhum arquivo.

**DEPOIS:** o pacote `workspace_agent` sobe e encerra. O domínio só guarda se o processo está no ar. O adaptador HTTP, da stdlib, escuta em `127.0.0.1` na porta que o sistema entregar e responde `GET /` com o nome `workspace-agent`, sem campo de pasta, chave ou segredo. O adaptador de janela chama o Chrome ou o Edge com `--app` nesse endereço. Sem os dois, o processo continua escutando. Sem `cursor-sdk`. Os testes usam um lançador gravador e não abrem navegador.

## 3. Arquivos impactados

| Path                              | Alteração                                           |
| --------------------------------- | --------------------------------------------------- |
| `pyproject.toml`                  | criar — pacote em `src/` e pytest, sem `cursor-sdk` |
| `src/workspace_agent/__init__.py` | criar — pacote importável                           |
| `src/workspace_agent/__main__.py` | criar — sobe e encerra o processo                   |
| `src/workspace_agent/domain.py`   | criar — estado no ar ou parado, sem socket          |
| `src/workspace_agent/http.py`     | criar — escuta em `127.0.0.1` e a página da raiz    |
| `src/workspace_agent/window.py`   | criar — Chrome ou Edge com `--app`                  |
| `tests/test_processo.py`          | criar — um teste por cenário                        |

## 4. Testes

| Task                                                 | Setup                                                         | Ação                         | Esperado                                                                  |
| ---------------------------------------------------- | ------------------------------------------------------------- | ---------------------------- | ------------------------------------------------------------------------- |
| 1.2 `test_domain_up_opens_no_socket`                 | domínio isolado                                               | marcar o processo como no ar | estado no ar e nenhum socket aberto pelo domínio                          |
| 2.1 `test_listen_address_is_loopback`                | lançador gravador                                             | subir o processo             | o endereço de escuta é `127.0.0.1`                                        |
| 2.2 `test_root_names_process_without_product_fields` | processo no ar                                                | `GET /`                      | 200, corpo com `workspace-agent` e sem campo de caminho, chave ou segredo |
| 2.3 `test_stop_closes_listener`                      | processo no ar                                                | encerrar                     | o endereço desta subida deixa de aceitar conexão                          |
| 3.1 `test_launcher_receives_app_flag`                | Chrome ou Edge disponível para o adaptador, lançador gravador | subir                        | a chamada leva `--app` e o `127.0.0.1` desta subida                       |
| 3.2 `test_missing_browser_keeps_listener`            | nenhum dos dois motores                                       | subir                        | a escuta em `127.0.0.1` continua e a janela fica fechada                  |

## 5. Riscos

- A porta muda a cada subida → o teste lê o endereço efetivo, e a janela usa esse mesmo endereço.
- Abrir o navegador de verdade no pytest → o teste troca o lançador por um gravador.
- A página desta change não é a do produto → o teste recusa campo de pasta, chave e segredo. As páginas entram nas changes seguintes.

## 6. TBD

- Nenhum bloqueio. Os caminhos da secção 3 ainda não estão no disco; o apply os cria. Não há API lida para citar.
