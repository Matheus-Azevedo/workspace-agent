# Code spec — `pastas`

Rastreio: RF-002 / tasks `1.1`–`3.3`

## 1. Código atual (lido)

- `src/workspace_agent/domain.py` — `Process` marca no ar ou parado. Não conhece pasta.
- `src/workspace_agent/http.py` — `Listener` em `127.0.0.1` e porta `0`. `GET /` devolve HTML só com `workspace-agent` e «O processo está no ar.». Outro caminho responde 404. `log_message` não escreve.
- `src/workspace_agent/__main__.py` — `start` sobe o domínio, a escuta e a janela. `stop` fecha a escuta. Não há lista nem arquivo de pastas.
- `src/workspace_agent/window.py` — acha Chrome ou Edge e lança `--app`. O perfil fica em `~/.local/share/workspace-agent/window-profile`.
- `src/workspace_agent/__init__.py` — versão `0.1.0`.
- `tests/test_processo.py` — sobe com lançador gravado. `test_root_names_process_without_product_fields` recusa `<form`, `<input` e os nomes de chave e segredo.
- `pyproject.toml` — pacote em `src/`, sem dependência de execução.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/domain.py`):** só `Process`.

**DEPOIS:** o mesmo arquivo ganha o catálogo de pasta. Recusa nome vazio, nome repetido e caminho que não é absoluto. Não abre socket e não consulta o disco.

**ANTES (`src/workspace_agent/http.py`):** `GET /` é o aviso de processo no ar.

**DEPOIS:** `GET /` identifica `workspace-agent` e oferece pasta na tela do desenho, com `class="screen"`, `class="topbar"`, as abas Pastas, Chave, Celular e Túnel, o botão Retirar e a folha `/base.css`. Lista vazia traz `Nenhuma pasta ainda.`. `POST /pastas/escolher`, `POST /pastas` e `POST /pastas/retirar` entram no mesmo servidor. Nome repetido mostra «Já existe uma pasta com esse nome.». A página não tem campo de chave da plataforma nem de segredo.

**ANTES (`src/workspace_agent/__main__.py`):** `start` não recebe arquivo de lista nem seletor.

**DEPOIS:** `start` recebe o JSON da lista e o seletor, ambos injetáveis. O padrão do JSON fica ao lado do perfil da janela, em `folders.json`.

**ANTES (`tests/test_processo.py`):** a raiz não pode ter formulário.

**DEPOIS:** esse teste passa a aceitar o formulário de pasta e as abas do desenho, e continua recusando campo de segredo. Os cenários de pasta ficam em `tests/test_pastas.py`.

## 3. Arquivos impactados

| Path                              | Alteração                                                         |
| --------------------------------- | ----------------------------------------------------------------- |
| `src/workspace_agent/domain.py`   | editar — catálogo de nome e caminho                               |
| `src/workspace_agent/folders.py`  | criar — gravar JSON, cadastrar, escolher e retirar                |
| `src/workspace_agent/http.py`     | editar — tela do desenho, `/base.css` e os três POST              |
| `src/workspace_agent/__main__.py` | editar — ligar lista, arquivo e seletor                           |
| `tests/test_processo.py`          | editar — a raiz oferece pasta, mostra as abas e segue sem segredo |
| `tests/test_pastas.py`            | criar — um teste por cenário da spec `pastas`                     |

## 4. Testes

| Task | Teste                                            | Setup                                 | Ação                                  | Esperado                                                                                  |
| ---- | ------------------------------------------------ | ------------------------------------- | ------------------------------------- | ----------------------------------------------------------------------------------------- |
| 1.1  | `test_domain_rejects_duplicate_without_socket`   | catálogo com um nome; socket recusado | cadastrar o mesmo nome                | lista igual e nenhum socket                                                               |
| 2.1  | `test_register_existing_directory`               | diretório temporário                  | cadastrar nome novo                   | lista tem o nome e o caminho, e o JSON também                                             |
| 2.2  | `test_register_duplicate_name_keeps_list`        | nome já gravado                       | cadastrar de novo                     | lista igual e a página contém `Nada foi gravado.`                                         |
| 2.2  | `test_register_empty_name_keeps_list`            | diretório que existe                  | nome vazio                            | lista igual e a página contém `Nada foi gravado.`                                         |
| 2.2  | `test_register_relative_path_keeps_list`         | caminho relativo                      | cadastrar                             | lista igual                                                                               |
| 2.2  | `test_register_missing_path_keeps_list`          | caminho absoluto ausente              | cadastrar                             | lista igual e a página contém `Nada foi gravado.`                                         |
| 2.3  | `test_remove_keeps_directory`                    | pasta cadastrada                      | confirmar retirada                    | nome some da lista e o diretório continua                                                 |
| 2.4  | `test_list_survives_new_start`                   | JSON já gravado                       | subir de novo com o mesmo arquivo     | a lista lida é a gravada                                                                  |
| 3.1  | `test_root_names_process_without_product_fields` | lista vazia                           | `GET /`                               | 200, `workspace-agent`, abas Chave e Túnel, sem segredo                                   |
| 3.1  | `test_empty_list_says_none`                      | lista vazia                           | `GET /`                               | corpo contém `Nenhuma pasta ainda.` e `Escolher pasta`                                    |
| 3.2  | `test_choose_shows_path_and_suggests_name`       | seletor devolve um diretório          | `POST /pastas/escolher` e ler `GET /` | a página mostra o caminho e sugere o nome do diretório                                    |
| 3.2  | `test_choose_without_path_skips_register`        | seletor não devolve caminho           | `POST /pastas/escolher`               | lista igual e a página não contém `Cadastrar pasta`                                       |
| 3.3  | `test_page_remove_confirmed`                     | pasta cadastrada                      | `POST /pastas/retirar`                | a lista deixa de ter o nome                                                               |
| 4.1  | `test_stylesheet_is_the_design`                  | processo no ar                        | `GET /base.css`                       | 200, corpo contém `.topbar` e `.screen { min-height: 100%`                                |
| 4.2  | `test_root_uses_design_screen`                   | lista vazia                           | `GET /`                               | `class="screen"`, `class="topbar"`, `/base.css`, abas Chave, Celular e Túnel, sem segredo |
| 4.3  | `test_register_dialog_uses_design_copy`          | seletor devolve um diretório          | `POST /pastas/escolher`               | `Cadastrar pasta`, `Único nesta máquina.` e `Escolhido no computador.`                    |
| 4.4  | `test_duplicate_name_uses_design_error`          | nome já gravado                       | cadastrar de novo                     | `Já existe uma pasta com esse nome.` e `Nada foi gravado.`                                |
| 4.5  | `test_remove_dialog_uses_design_copy`            | pasta cadastrada                      | `GET /retirar?nome=`                  | a pergunta, `Cancelar` e `O celular deixa de ver essa pasta.`                             |

## 5. Riscos

- O teste atual da raiz recusa `<form` e `<input` → o apply atualiza esse teste no mesmo momento em que a página passa a oferecer pasta.
- O seletor real abre diálogo → o teste injeta o lançador e não chama zenity nem kdialog.
- A escolha pendente mora na memória desta subida → o teste lê a página na mesma escuta.

## 6. TBD

- nenhum
