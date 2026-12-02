# Code spec — `visual`

Rastreio: desenho `docs/design/pastas.html` / tasks `1.1`–`2.4`

## 1. Código atual (lido)

- `src/workspace_agent/http.py` — `render_page` monta HTML sem folha e sem as classes do desenho. `GET /` e `GET /retirar` devolvem essa página. Não há rota de CSS.
- `src/workspace_agent/folders.py` — a recusa grava só `notice` com «Nada foi gravado.». Não guarda o código da recusa.
- `docs/design/base.css` — classes `screen`, `topbar`, `brand`, `phrase`, `item`, `btn`, `dialog`, `notice`.
- `docs/design/pastas.html` — a tela `.screen` é o produto. O `mocknav` e as variantes são o catálogo.
- `tests/test_pastas.py` — procura as frases. `tests/test_processo.py` recusa chave, segredo e túnel no corpo.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/http.py`):** HTML solto, sem `/base.css`.

**DEPOIS:** a página é a `div.screen` com a barra, a frase, os itens e os diálogos. `GET /base.css` lê `docs/design/base.css` e acrescenta a tela cheia.

**ANTES (`src/workspace_agent/folders.py`):** a recusa não distingue o motivo.

**DEPOIS:** `reason` guarda `duplicate_name`, `empty_name`, `missing_path` ou `relative_path`. A lista e o aviso não mudam.

## 3. Arquivos impactados

| Path                             | Alteração                                      |
| -------------------------------- | ---------------------------------------------- |
| `src/workspace_agent/http.py`    | editar — tela do desenho e `GET /base.css`     |
| `src/workspace_agent/folders.py` | editar — guardar o código da recusa            |
| `tests/test_visual.py`           | criar — um teste por cenário desta change      |

## 4. Testes

| Task | Teste | Setup | Ação | Esperado |
| ---- | ----- | ----- | ---- | -------- |
| 1.1 | `test_stylesheet_is_the_design` | processo no ar | `GET /base.css` | 200, corpo contém `.topbar` e `.screen { min-height: 100%` |
| 2.1 | `test_root_uses_design_screen` | lista vazia | `GET /` | `class="screen"`, `class="topbar"`, `/base.css`, `Nenhuma pasta ainda.`, `Escolher pasta`, sem chave, segredo nem túnel |
| 2.2 | `test_register_dialog_uses_design_copy` | seletor devolve um diretório | `POST /pastas/escolher` | `Cadastrar pasta`, `Único nesta máquina.`, `Escolhido no computador.`, caminho e nome |
| 2.3 | `test_duplicate_name_uses_design_error` | nome já gravado | cadastrar de novo | `Já existe uma pasta com esse nome.` e `Nada foi gravado.` |
| 2.4 | `test_remove_dialog_uses_design_copy` | pasta cadastrada | `GET /retirar?nome=` | a pergunta, `Cancelar` e `O celular deixa de ver essa pasta.` |

## 5. Riscos

- O teste da raiz recusa a palavra túnel → a aba das outras páginas não entra no HTML.
- A folha é lida do repositório → o teste usa o arquivo real em `docs/design/base.css`.

## 6. TBD

- nenhum
