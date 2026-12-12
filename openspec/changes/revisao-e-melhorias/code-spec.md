# Code spec — `revisao-e-melhorias`

Rastreio: tasks `1.1` a `10.1`. A janela é o Code-OSS em `Remote-Agent/code-oss` mais a extensão em `editor-extension/`. Os dois gits continuam separados.

## 1. Código atual (lido)

- `src/workspace_agent/window.py` — lança `code-oss` com `--extensionDevelopmentPath` e, se houver, o argumento da pasta
- `src/workspace_agent/__main__.py` — passa `folders.catalog.chosen` para a janela; `select` grava o nome, não o caminho
- `src/workspace_agent/editor_settings.py` — `worktrees` é um callable que devolve nomes; Skills agrupa por id; Detalhes não traz o bloco da chave
- `src/workspace_agent/gallery.py` — `_row` grava `mark` com a primeira letra e não a imagem da ficha
- `src/workspace_agent/http.py` — Logs em `/logs` é a página antiga; a metade da janela não tem `/editor/logs`
- `src/workspace_agent/runs.py` — o chat não trata `/worktree`, `/apply-worktree`, `/delete-worktree` nem `/best-of-n`
- `src/workspace_agent/journal.py` — `entries` já devolve a ação mais recente primeiro
- `editor-extension/extension.js` — Worktree mostra o título e uma lista; Logs é só `<h2>Logs</h2>`; o zoom só muda uma variável
- `editor-extension/extensoes.html` — a marca é a letra em `.ext-mark`
- `editor-extension/chat.html` — `.menu` e `.uso-aviso` usam `display: flex`, o que vence o atributo `hidden`
- `editor-extension/configuracoes.html` — Detalhes não tem Trocar nem Apagar da chave; Adicionar skill não envia ação
- `Remote-Agent/code-oss/src/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.ts` — `TREE_WIDTH` é 188 e `balance` / `toggleFilesTree` reaplicam esse valor; Problemas esconde a barra lateral e o editor
- `Remote-Agent/code-oss/src/vs/workbench/browser/parts/titlebar/commandCenterControl.ts` — o centro do quick open já diz «Pesquisar arquivos por nome»
- `Remote-Agent/code-oss/src/vs/workbench/browser/parts/titlebar/windowTitle.ts` — `getCommandCenterLabel` prefixa `[Extension Development Host]` e, sem pasta, cai em `Search`
- `Remote-Agent/code-oss/src/vs/workbench/contrib/chat/browser/agentSessions/experiments/agentTitleBarStatusWidget.ts` — o widget de Agents ocupa o centro e usa `getCommandCenterLabel`
- `Remote-Agent/code-oss/src/vs/workbench/contrib/search/browser/searchQuickAccess.contribution.ts` — o placeholder do Ctrl+P é `Search files by name...`
- `Remote-Agent/code-oss/src/vs/workbench/common/theme.ts` — `statusBar.noFolderBackground` é `#68217A`
- `Remote-Agent/code-oss/out/...` — os `.js` acima são o que `scripts/code.sh` carrega com `VSCODE_DEV=1`

## 2. ANTES / DEPOIS

**ANTES (`shell.contribution.ts`):** a listagem de Arquivos volta a 188 px ao trocar de painel, recolher ou reabrir.
**DEPOIS:** a largura arrastada fica em `workspaceAgent.filesTreeWidth` e os três caminhos devolvem esse valor.

**ANTES (`gallery.py` e `extensoes.html`):** cada item mostra uma letra.
**DEPOIS:** a busca e as instaladas mostram a imagem da ficha no Open VSX. Sem imagem na ficha, a janela não inventa letra.

**ANTES (Worktree):** o painel lista nomes e não cria checkout. O chat não tem os quatro comandos.
**DEPOIS:** `src/workspace_agent/worktrees.py` cria o checkout fora da pasta principal, lê `.cursor/worktrees.json` e o chat trata os quatro comandos. A lista é só a da pasta escolhida.

**ANTES (título e barra azul):** o centro mostra `[Extension Development Host] Search` e, sem pasta, a barra é `#68217A`.
**DEPOIS:** Agents fica oculto, o centro fica «Pesquisar arquivos por nome», o prefixo de Extension Development Host sai do produto, Ctrl+P usa o mesmo texto e a barra fica `#007ACC`. A pasta escolhida abre pelo caminho.

**ANTES (`extension.js` zoom):** Ctrl e +, Ctrl e - e Ctrl e 0 não mudam o tamanho da janela.
**DEPOIS:** o comando no workbench redimensiona a janela a partir do tamanho em zoom 1.

## 3. Arquivos impactados

| Path                                                                    | Alteração                                                             |
| ----------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `src/workspace_agent/worktrees.py`                                      | criar — checkout, preparação, aplicar, apagar, best-of-n              |
| `src/workspace_agent/runs.py`                                           | editar — comandos no chat e cwd do checkout                           |
| `src/workspace_agent/editor_settings.py`                                | editar — checkouts da pasta, bloco da chave, skills em quatro origens |
| `src/workspace_agent/gallery.py`                                        | editar — ícone da ficha                                               |
| `src/workspace_agent/http.py`                                           | editar — `GET /editor/logs`                                           |
| `src/workspace_agent/__main__.py`                                       | editar — abrir o caminho da pasta escolhida                           |
| `editor-extension/extension.js`                                         | editar — painéis, zoom e pasta                                        |
| `editor-extension/extensoes.html`                                       | editar — imagem no lugar da letra                                     |
| `editor-extension/chat.html`                                            | editar — modos fechados, aviso e parâmetros                           |
| `editor-extension/configuracoes.html`                                   | editar — chave e skills                                               |
| `Remote-Agent/code-oss/.../shell.contribution.ts` e o `.js` em `out/`   | editar — largura, Problemas, Open Changes, zoom                       |
| `Remote-Agent/code-oss/.../windowTitle.ts` e o `.js`                    | editar — sem o rótulo Extension Development Host                      |
| `Remote-Agent/code-oss/.../searchQuickAccess.contribution.ts` e o `.js` | editar — placeholder em português                                     |
| `Remote-Agent/code-oss/.../theme.ts` e o `.js`                          | editar — barra `#007ACC` sem pasta                                    |
| `tests/test_revisao.py`                                                 | criar — um teste por cenário                                          |

## 4. Testes

| Task | Setup                                                      | Ação                                                                                             | Esperado                                                                                                                                                        |
| ---- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1  | repositório git temporário e `.cursor/worktrees.json`      | abrir Worktree, `/worktree`, `/apply-worktree`, `/delete-worktree`, `/best-of-n`, trocar a pasta | checkout fora da pasta principal; a principal só muda no apply; a preparação lê as três chaves e no Unix corre a de Unix; a outra pasta não lista esse checkout |
| 2.1  | largura guardada 372                                       | trocar de painel, recolher e reabrir a janela                                                    | a listagem volta a 372, não a 188                                                                                                                               |
| 3.1  | ficha com `files.icon` em `https://open-vsx.org`           | listar e buscar                                                                                  | o item traz a URL da imagem; a página não desenha a letra; marketplace da Microsoft não entra                                                                   |
| 4.1  | pasta escolhida pelo nome                                  | lançar a janela                                                                                  | o argumento é o caminho; o centro e o Ctrl+P dizem «Pesquisar arquivos por nome»; o rótulo Extension Development Host não entra                                 |
| 4.2  | zoom 1 e tamanho base                                      | Ctrl e +, Ctrl e - e Ctrl e 0                                                                    | o tamanho muda e 0 devolve o tamanho base                                                                                                                       |
| 5.1  | journal com chave, segredo, URL do túnel e texto de prompt | abrir Logs                                                                                       | o mais recente vem primeiro e esses quatro não aparecem                                                                                                         |
| 6.1  | contrato da barra                                          | ler a cor e o comando de Problemas                                                               | `#007ACC`, 22 px, e Problemas abre na metade da esquerda                                                                                                        |
| 7.1  | chat.html                                                  | ler o menu                                                                                       | os modos nascem fechados e cada um tem a linha de descrição                                                                                                     |
| 7.2  | fio com markdown, pensamento, plano, pergunta e ferramenta | renderizar                                                                                       | esses tipos entram; a barra é fina; o aviso tem a margem do compositor; o modelo marcado lista os parâmetros                                                    |
| 8.1  | pasta escolhida                                            | abrir Arquivos                                                                                   | a árvore é a do caminho; o recolhimento fica na barra do editor antes de Open Changes                                                                           |
| 9.1  | conta com chave                                            | abrir Detalhes                                                                                   | consumo ou «Não leu o consumo.»; link azul; volta Contas; Trocar e Apagar; a chave não está no documento                                                        |
| 10.1 | pasta da pessoa vazia                                      | Adicionar skill e Desligar                                                                       | o arquivo nasce na pasta; Desligar não apaga                                                                                                                    |

## 5. Riscos

- O workbench que a janela abre é o `out/` de `code-oss`. Mudar só o `.ts` não aparece. O `.js` correspondente muda junto. Os gits não se juntam.
- Sem ícone na ficha, a linha fica sem imagem. A letra não substitui.
- Checkout usa `git` local. Sem repositório, a lista fica vazia e não inventa nome.

## 6. TBD

- nenhum
