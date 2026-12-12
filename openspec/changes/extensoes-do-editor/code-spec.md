# Code spec — `extensoes-do-editor`

Rastreio: tasks `1.1`. Lei visual: `docs/design/editor.html`. ADRs: ADR-001, ADR-002, ADR-004.

## 1. Código atual (lido)

- `editor-extension/extension.js` — a vista `workspaceAgent.extensoes` é um HTML fixo com a busca e os títulos Instaladas e Recomendadas, sem itens e sem pedido à escuta
- `editor-extension/shell.json` — a faixa tem os seis painéis e `extensionSections` Instaladas e Recomendadas
- `editor-extension/package.json` — a vista `wa-extensoes` já está na faixa, antes de Configurações
- `src/workspace_agent/window.py` — o lançamento leva `--user-data-dir` e `--extensionDevelopmentPath`; não leva `--extensions-dir`
- `src/workspace_agent/copy_store.py` — `ensure_editor_dir` cria `editor/User`; não cria `editor/extensions`
- `src/workspace_agent/editor_settings.py` — `paint_icons` pinta a prévia da aba Temas; Material Icon Theme e VSCode Icons não dependem de uma extensão instalada; plugins de MCP ficam em `mcp.json` com origem `marketplace`
- `src/workspace_agent/http.py` — a escuta da janela está em `127.0.0.1` e tem `/editor/chat` e `/editor/configuracoes`; não tem galeria
- `docs/design/editor.html` — a metade tem a busca «Buscar extensões no Open VSX», INSTALADAS, RECOMENDADAS, marca, nome, uma linha, Ativa ou Instalar; os nomes Ícones, Português (Brasil) e EditorConfig estão nesse arquivo
- `tests/test_janela.py` — `extension.js` contém Instaladas e Recomendadas e não contém `https://open-vsx.org` nem `marketplace.visualstudio.com`

## 2. ANTES / DEPOIS

**ANTES (`editor-extension`):** a metade não lista extensão nenhuma e não fala com o processo.
**DEPOIS:** `extensoes.html` repete a busca, as duas seções e a linha de cada item. Os nomes vêm da resposta. Os três nomes do desenho continuam só em `editor.html`. A faixa, as metades, a listagem de Arquivos, as abas de Configurações, o chat e `editor.html` não mudam.

**ANTES (`window.py`):** as extensões do Code-OSS iriam para a pasta padrão do produto.
**DEPOIS:** `--extensions-dir` aponta para `editor/extensions`, dentro do `--user-data-dir` desta cópia.

**ANTES (sem galeria):** não há consulta nem cópia de `.vsix`.
**DEPOIS:** a busca e as recomendadas pedem `https://open-vsx.org`. Outro host, inclusive `marketplace.visualstudio.com`, não é chamado. A lista instalada lê só `editor/extensions`. `~/.cursor/extensions` e `~/.vscode/extensions` não entram nessa lista. O `.vsix` que já está numa dessas pastas é extraído para `editor/extensions` e o arquivo de origem não é reescrito. Pacote com `engines.cursor`, sem `engines.vscode`, ou com `enabledApiProposals`, não é gravado e não fica Ativa.

**ANTES (`editor_settings.py`):** a prévia da aba Temas pinta Material Icon Theme sem a extensão.
**DEPOIS:** a prévia permanece. O workbench só aplica `material-icon-theme` e `vscode-icons` quando o pacote instalado contribui com esse tema. Minimal (Cursor) e Seti (Cursor) continuam sem pacote extra.

## 3. Arquivos impactados

| Path                                     | Alteração                                                                      |
| ---------------------------------------- | ------------------------------------------------------------------------------ |
| `src/workspace_agent/gallery.py`         | criar — Open VSX, lista local, cópia do `.vsix` e recusa da API fechada        |
| `src/workspace_agent/window.py`          | editar — `--extensions-dir` em `editor/extensions`                             |
| `src/workspace_agent/copy_store.py`      | editar — criar `editor/extensions`                                             |
| `src/workspace_agent/editor_settings.py` | editar — `fileIconPaints` a partir da extensão instalada                       |
| `src/workspace_agent/http.py`            | editar — `GET` e `POST /editor/extensoes` só na escuta em `127.0.0.1`          |
| `src/workspace_agent/__main__.py`        | editar — a mesma pasta do `--extensions-dir` e o cliente Open VSX              |
| `editor-extension/extensoes.html`        | criar — metade da galeria                                                      |
| `editor-extension/extension.js`          | editar — a vista fala com `/editor/extensoes`; o tema de ícone espera o pacote |
| `tests/test_extensoes.py`                | criar — um teste por cenário                                                   |
| `tests/test_janela.py`                   | editar — Instaladas e Recomendadas passam a ser lidas em `extensoes.html`      |
| `docs/design/editor.html`                | não alterar                                                                    |
| `editor-extension/shell.json`            | não alterar                                                                    |
| `editor-extension/configuracoes.html`    | não alterar                                                                    |
| `editor-extension/chat.html`             | não alterar                                                                    |
| `Remote-Agent/code-oss`                  | não alterar                                                                    |

`skills-na-run` e `comandos-do-editor` não entram. A origem «marketplace» da aba MCP e plugins continua sendo o catálogo de plugins.

## 4. Testes

| Task | Setup                                                                           | Ação                        | Esperado                                                                                                                                                                      |
| ---- | ------------------------------------------------------------------------------- | --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1  | `extensoes.html` e `editor.html`                                                | ler a metade                | há a busca «Buscar extensões no Open VSX», INSTALADAS, RECOMENDADAS, marca, nome, uma linha, Ativa e Instalar; Ícones, Português (Brasil) e EditorConfig seguem só no desenho |
| 1.1  | cliente falso                                                                   | buscar                      | a URL é `https://open-vsx.org`; `marketplace.visualstudio.com` não é chamado                                                                                                  |
| 1.1  | o mesmo pacote no Open VSX e em `~/.cursor/extensions`                          | instalar pela galeria       | a cópia em `editor/extensions` é a do Open VSX; a pasta do Cursor não muda                                                                                                    |
| 1.1  | `.vsix` já em `~/.cursor/extensions` ou `~/.vscode/extensions`                  | instalar esse arquivo       | a lista, antes, não mostra essas pastas; a cópia fica em `editor/extensions`; o arquivo de origem continua igual                                                              |
| 1.1  | pacote com `engines.cursor`, sem `engines.vscode`, ou com `enabledApiProposals` | instalar                    | não há pasta nova e o estado não é Ativa                                                                                                                                      |
| 1.1  | plugin com origem marketplace                                                   | abrir a galeria e a aba MCP | o plugin não entra na galeria; a origem marketplace continua na aba                                                                                                           |
| 1.1  | Material Icon Theme e VSCode Icons instalados ou ausentes                       | perguntar se pinta          | pintam só com o pacote em `editor/extensions`; Seti pinta sem pacote                                                                                                          |
| 1.1  | escuta                                                                          | `GET /editor/extensoes`     | a rota está na escuta em `127.0.0.1`; a resposta não traz a chave; a escuta da casa não tem essa rota                                                                         |
| 1.1  | `shell.json` e o chat                                                           | ler a faixa                 | os painéis e o chat permanecem                                                                                                                                                |

## 5. Riscos

- A prévia da aba Temas continua pintando Material Icon Theme no documento. Quem pinta a árvore do workbench é a extensão instalada.
- O cliente padrão dos testes é vazio. O processo real usa o cliente do Open VSX. O pytest não abre essa rede.
- A chave não entra no JSON da galeria nem no log. A rota só existe na escuta em `127.0.0.1`.

## 6. TBD

- nenhum
