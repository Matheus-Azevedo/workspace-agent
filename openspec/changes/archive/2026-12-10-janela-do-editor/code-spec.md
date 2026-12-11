# Code spec — `janela-do-editor`

Rastreio: tasks `1.1`–`2.9`. Lei visual: `docs/design/editor.html`.

## 1. Código atual (lido)

- `src/workspace_agent/window.py` — abre Chrome ou Edge com `--app` e `--user-data-dir` em `window-profile`
- `src/workspace_agent/__main__.py` — sobe a escuta, a casa e essa janela; `main` encerra quando `Listener.window_left` vê o pulso parado
- `src/workspace_agent/folders.py` — `folders.json` em `$XDG_DATA_HOME/workspace-agent` ou `~/.local/share/workspace-agent`, sem pasta escolhida
- `src/workspace_agent/keys.py` — uma chave em `platform-key.json`, modo `0600`, campos `name`, `email`, `key`
- `src/workspace_agent/phone.py` — `phone-secret.json` ao lado, modo `0600`
- `src/workspace_agent/models.py` — `model.json` ao lado do arquivo da chave
- `src/workspace_agent/http.py` — `GET /` é a página de Configurações e Logs; `HomeListener` em `/conversas` lê a memória de `Runs`
- `src/workspace_agent/runs.py` — `list_conversations` monta o JSON do quadro em memória
- `src/workspace_agent/domain.py` — `Catalog` só tem a lista de pastas
- `docs/design/editor.html` — barra, faixa de 48 px, duas metades, zoom e a barra `#007ACC`
- `tests/test_processo.py` — o lançador de teste ainda espera `--app` com a URL do `Listener`

Não há `accounts.json`, `editor/`, `browser/<id>/`, `repositorios.json`, `mcp.json`, `skills.json`, `conversations.json` nem extensão.

## 2. ANTES / DEPOIS

**ANTES (`window.py`):** `open_window` procura `google-chrome` ou `microsoft-edge` e lança `--app` com o perfil `window-profile`.
**DEPOIS:** procura `code-oss`. Lança esse executável com `--user-data-dir` em `editor/` e `--extensionDevelopmentPath` na extensão deste repositório. Não lança o Chrome. `which` e `launch` continuam injetáveis.

**ANTES (`__main__.py`):** fechar é o pulso da página.
**DEPOIS:** o processo do Code-OSS que saiu também encerra o runtime, depois de gravar o diretório desta cópia. A escuta da casa permanece a API do celular.

**ANTES (`keys.py`):** um objeto com `name`, `email` e `key`.
**DEPOIS:** o mesmo objeto ganha `active` e `accounts` (`id`, `name`, `email`, `key`), modo `0600`. O caminho padrão passa a `accounts.json`. Se só existir `platform-key.json`, o arranque sem caminho explícito copia para `accounts.json` e remove o antigo. `read_platform_key` e `load_gate` continuam a ler o objeto do topo, que espelha a conta ativa.

**ANTES:** não há perfil `browser/<id>/`.
**DEPOIS:** cada conta tem esse diretório, modo `0700`, fora de `editor/` e fora do perfil do navegador do sistema. Relogar não apaga o que está lá. Sair tira a conta da lista e deixa perfil, conversas, servidores e tokens. Apagar remove o perfil e esses dados dessa conta. `PlatformKeys.delete` continua a apagar o arquivo inteiro, como a página atual, e também o perfil da conta que estava ativa.

**ANTES (`GET /`):** Configurações e Logs.
**DEPOIS:** a mesma página. O chat não entra nela. A janela aberta é o Code-OSS.

## 3. Arquivos impactados

| Path                                                                                                               | Alteração                                                                     |
| ------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------- |
| `src/workspace_agent/copy_store.py`                                                                                | criar — diretório da cópia, contas, perfil, gravação ao fechar, filtro de MCP |
| `src/workspace_agent/editor_shell.py`                                                                              | criar — casca testável: zoom, painéis, busca, barra                           |
| `src/workspace_agent/window.py`                                                                                    | editar — sobe o `code-oss`                                                    |
| `src/workspace_agent/__main__.py`                                                                                  | editar — processo da janela e gravação ao parar                               |
| `src/workspace_agent/keys.py`                                                                                      | editar — `accounts` e perfil                                                  |
| `src/workspace_agent/folders.py`                                                                                   | editar — pasta escolhida e o mesmo diretório                                  |
| `src/workspace_agent/domain.py`                                                                                    | editar — `Catalog.chosen`                                                     |
| `editor-extension/shell.json`                                                                                      | criar — números e cópia desta change                                          |
| `editor-extension/package.json`                                                                                    | criar — comandos, teclas e vistas                                             |
| `editor-extension/extension.js`                                                                                    | criar — zoom, vistas e comandos do workbench                                  |
| `Remote-Agent/code-oss/src/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.ts`                      | editar — a listagem de Arquivos recolhe e volta na barra do editor            |
| `tests/test_janela.py`                                                                                             | criar — um teste por cenário                                                  |
| `tests/test_processo.py`                                                                                           | editar — o lançador deixa de esperar `--app`                                  |
| `docs/CONVENCOES-APP.md`, `docs/03-arquitetura-e-stack.md`, `docs/adr/ADR-001-processo-python-sdk.md`, `README.md` | editar — a janela é o Code-OSS                                                |

A página de Configurações, o chat completo, a busca no Open VSX e as skills na run não entram aqui.

## 4. Testes

| Task | Setup                                             | Ação                           | Esperado                                                                                                    |
| ---- | ------------------------------------------------- | ------------------------------ | ----------------------------------------------------------------------------------------------------------- |
| 1.1  | contrato da casca                                 | ler cores                      | as cores de `editor.html`                                                                                   |
| 1.2  | processo no ar, quadro com um agente              | `GET /conversas` com o segredo | 200 com esse agente; o lançamento não é Chrome                                                              |
| 1.3  | processo no ar                                    | `GET /`                        | 200, sem o compositor do chat                                                                               |
| 2.1  | `which` devolve `code-oss`                        | subir                          | argv com `--user-data-dir` e a extensão; sem marketplace da Microsoft; arquivos e terminal são do workbench |
| 2.2  | processo do editor já saiu                        | consultar a saída              | a janela conta como fechada; ao parar, `editor/` existe                                                     |
| 2.2  | metade em Terminal                                | abrir Configurações            | o painel troca e o chat continua montado                                                                    |
| 2.3  | contrato                                          | ler a faixa                    | 48 px, `#333333`, ordem dos ícones, Configurações no fim                                                    |
| 2.4  | contrato e settings do `editor/`                  | ler                            | Dark+ e barra `#007ACC` com 22 px                                                                           |
| 2.5  | zoom 1,1                                          | tecla 0                        | volta a 1; o passo fica entre 0,5 e 2                                                                       |
| 2.6  | ramos `main` e `dev`, atual `main`                | checkout                       | `main` marcado                                                                                              |
| 2.6  | painel qualquer                                   | Problemas                      | a metade passa a Problemas e o chat continua                                                                |
| 2.6  | barra na linha 1                                  | confirmar `4:2`                | o rótulo fica `Ln 4, Col 2`                                                                                 |
| 2.6  | arquivo marcado                                   | ler a cor                      | `#04395E`                                                                                                   |
| 2.7  | busca fechada                                     | abrir a pesquisa               | o campo continua com 22 px                                                                                  |
| 2.7  | pasta com dois nomes                              | Ctrl e P                       | a lista é a dessa pasta                                                                                     |
| 2.7  | —                                                 | Ctrl, Shift e P                | os oito comandos                                                                                            |
| 2.7  | janela aberta, processo no ar                     | minimizar                      | a janela some por inteiro e o processo continua                                                             |
| 2.7  | maximizada                                        | restaurar                      | deixa de estar maximizada e o zoom não muda                                                                 |
| 2.7  | pasta aberta                                      | fechar e abrir                 | a pasta é a mesma                                                                                           |
| 2.8  | `XDG_DATA_HOME` num temporário                    | fechar                         | JSON na raiz desse diretório, `editor/` dentro, nada em `.cursor` nem em `.config/Cursor`                   |
| 2.8  | duas contas, dois cookies                         | gravar                         | cada cookie no `browser/<id>/` da sua conta, modo `0700`                                                    |
| 2.8  | cookie no perfil                                  | relogar                        | o cookie continua                                                                                           |
| 2.8  | conta na lista                                    | sair                           | sai da lista; perfil, conversa, servidor e token ficam                                                      |
| 2.8  | conta com perfil e dados                          | apagar                         | somem o perfil, a conversa, o servidor e o token dessa conta                                                |
| 2.8  | arquivo de conversas com marca, quadro em memória | `GET /conversas`               | a resposta traz a memória e não a marca do disco                                                            |
| 2.8  | chave gravada e um fio                            | fechar                         | `accounts.json` em `0600`; a chave não está em `conversations.json`                                         |
| 2.8  | MCP de duas contas                                | filtrar a run                  | só os ligados da conta em uso                                                                               |
| 2.8  | arquivo legado `platform-key.json`                | adotar                         | a chave passa para `accounts.json` e o legado sai                                                           |
| 2.9  | Arquivos aberto                                   | ícone antes de Open Changes    | a listagem some e volta; o chat fica na mesma largura                                                       |

## 5. Riscos

- O código do workbench está em `Remote-Agent/code-oss`, commit `689f4929` de `microsoft/vscode`. A barra de título desse código mostra `workspace-agent`, a pasta e «Pesquisar arquivos por nome». O comando `code-oss` sobe o build desse código, do ramo `workspace-agent` de `Matheus-Azevedo/vscode`.
- `code-oss` ausente no `PATH` deixa `window_open` falso e a escuta no ar, como já acontece sem Chrome.
- Zoom de 0,1 é o do contrato. O zoom nativo do workbench tem outro passo. A extensão guarda o fator do contrato.

## 6. TBD

- nenhum
