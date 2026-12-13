# Code spec — `revisao-e-melhorias`

Rastreio: tasks `1.1` a `14.8`. A janela é o Code-OSS em `Remote-Agent/code-oss` mais a extensão em `editor-extension/`. Os dois gits continuam separados.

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

### Tarefas 11 a 14 (depois desta passagem)

- `src/workspace_agent/repos.py` — conexão por conta, serviço e usuário; `whoami` e `list_repos`; `rows` com uma linha por conexão
- `src/workspace_agent/mcp_servers.py` — registro, `probe`, login OAuth, `run_servers` no formato do SDK
- `src/workspace_agent/plugins.py` — marketplace, repositório, máquina, skills e servidores do plugin
- `src/workspace_agent/questions.py` — pergunta pendente que segura a run
- `src/workspace_agent/editor_settings.py` — várias conexões, pesquisa, remover, formulários, `servers_for_run`, `run_skills`
- `src/workspace_agent/sdk_run.py` — `mcp_servers`, `read_skill` e `ask_question`; lê `linesAdded` / `generateImage`
- `src/workspace_agent/runs.py` — `editor_document` puxa a run; pergunta pendente; Construir
- `src/workspace_agent/chat.py` — markdown completo, imagem, plano com estado, pergunta e verbos
- `editor-extension/extension.js` — atualiza o chat a cada 700 ms; Copiar e citação relativa
- `editor-extension/chat.html` — redesenho só quando muda; pensamento aberto sobrevive
- `editor-extension/configuracoes.html` — linhas por conexão, pesquisa, remover, formulários
- `tests/test_melhorias.py` — um teste por cenário das tarefas 11 a 14
- `.venv/.../cursor_sdk/types.py` — `AgentOptions.mcp_servers`, `SendOptions.mcp_servers` e `mode`, `LocalAgentOptions.custom_tools` e `setting_sources`
- `.venv/.../@cursor/sdk/dist/esm/931.js` — `askQuestionInteractionQuery` continua recusada nas runs locais; a pergunta própria do processo cobre o caso
- `github.com/cursor/plugins` — `.cursor-plugin/marketplace.json` lista os plugins do marketplace

## 2. ANTES / DEPOIS

**ANTES (`shell.contribution.ts`):** a listagem de Arquivos volta a 188 px ao trocar de painel, recolher ou reabrir.
**DEPOIS:** Arquivos e Source Control ocupam a metade esquerda inteira, sem o editor ao lado. `onWillOpenEditor` leva ao Visualizador (`wa-visualizador`), que esconde a barra lateral e mostra só o editor. O recolhimento e a largura guardada saem.

**ANTES (`gallery.py` e `extensoes.html`):** cada item mostra uma letra.
**DEPOIS:** a busca e as instaladas mostram a imagem da ficha no Open VSX. Sem imagem na ficha, a janela não inventa letra.

**ANTES (Worktree):** o painel lista nomes e não cria checkout. O chat não tem os quatro comandos.
**DEPOIS:** `src/workspace_agent/worktrees.py` cria o checkout fora da pasta principal, lê `.cursor/worktrees.json` e o chat trata os quatro comandos. A lista é só a da pasta escolhida. O ícone Worktree sai da faixa e `worktree.html` é apagado; a faixa abre `workbench.view.scm`.

**ANTES (título e barra azul):** o centro mostra `[Extension Development Host] Search` e, sem pasta, a barra é `#68217A`.
**DEPOIS:** Agents fica oculto, o centro fica «Pesquisar arquivos por nome», o prefixo de Extension Development Host sai do produto, Ctrl+P usa o mesmo texto e a barra fica `#007ACC`. A pasta escolhida abre pelo caminho.

**ANTES (`extension.js` zoom):** Ctrl e +, Ctrl e - e Ctrl e 0 não mudam o tamanho da janela.
**DEPOIS:** o comando no workbench redimensiona a janela a partir do tamanho em zoom 1.

**ANTES (Repositórios):** um token por conta e serviço; a linha não mostra o usuário; nada lista repositórios.
**DEPOIS:** `src/workspace_agent/repos.py` grava uma conexão por conta, serviço e usuário, pergunta ao serviço o usuário do token e lista os repositórios sob pedido. A aba desenha uma linha por conexão e a linha de conectar mais uma.

**ANTES (MCP e plugins):** o servidor é só um nome; o plugin é só um nome; a run não recebe servidor.
**DEPOIS:** `src/workspace_agent/mcp_servers.py` grava comando ou endereço, lê estado e ferramentas do servidor, faz o login OAuth e monta os `mcp_servers` da conta em uso. `src/workspace_agent/plugins.py` pesquisa o marketplace, instala do marketplace, de um repositório ou desta máquina, lê skills e servidores do plugin e remove. A aba ganha pesquisa e Remover.

**ANTES (Skills e pergunta na run):** a run não recebe skill; a pergunta nativa é recusada pelo SDK.
**DEPOIS:** `src/workspace_agent/questions.py` guarda a pergunta pendente de cada agente. `sdk_run.py` cria o agente e retoma com duas ferramentas próprias: `skills` (lista e lê as ligadas) e `ask_question` (espera a resposta do chat).

**ANTES (fio):** a metade não atualiza sozinha; o markdown é curto; imagem, plano, diff e verbo leem campos que o SDK não manda.
**DEPOIS:** `runs.editor_document` puxa as linhas da run em curso; `extension.js` pergunta a cada 700 ms enquanto há run; `chat.py` cobre o markdown completo, a imagem por `/editor/imagem/<n>`, o plano com estado, a pergunta respondida e os verbos de cada ferramenta; `chat.html` só redesenha quando muda e guarda o pensamento aberto; Construir envia em modo Agente.

## 3. Arquivos impactados

| Path                                                                    | Alteração                                                             |
| ----------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `src/workspace_agent/worktrees.py`                                      | criar — checkout, preparação, aplicar, apagar, best-of-n, `panel`     |
| `editor-extension/worktree.html`                                        | apagar — a faixa usa a Source Control nativa                          |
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
| `src/workspace_agent/repos.py`                                          | criar — conexões, usuário do token e lista de repositórios            |
| `src/workspace_agent/mcp_servers.py`                                    | criar — registro, leitura das ferramentas, login OAuth e run          |
| `src/workspace_agent/plugins.py`                                        | criar — marketplace, repositório, máquina, skills e servidores        |
| `src/workspace_agent/questions.py`                                      | criar — pergunta pendente por agente                                  |
| `src/workspace_agent/editor_settings.py`                                | editar — ações de conexões, servidores, plugins e skills da run       |
| `src/workspace_agent/copy_store.py`                                     | editar — `mcp.json` em `0600` com variável, cabeçalho ou acesso       |
| `src/workspace_agent/sdk_run.py`                                        | editar — `mcp_servers`, ferramentas próprias e linhas do SDK          |
| `src/workspace_agent/runs.py`                                           | editar — puxar na metade, pergunta pendente, Construir                |
| `src/workspace_agent/chat.py`                                           | editar — markdown, imagem, plano, pergunta e ferramentas              |
| `src/workspace_agent/http.py`                                           | editar — `/editor/imagem/<n>`, `/mcp/retorno` e rede real             |
| `src/workspace_agent/__main__.py`                                       | editar — ligar servidores, skills e perguntas à porta do SDK          |
| `editor-extension/extension.js`                                         | editar — atualizar o chat, copiar, abrir citação e link               |
| `editor-extension/chat.html`                                            | editar — redesenho só quando muda, pergunta, imagem                   |
| `editor-extension/configuracoes.html`                                   | editar — conexões, pesquisa, remover, formulários                     |
| `tests/test_melhorias.py`                                               | criar — um teste por cenário das tarefas 11 a 14                      |

## 4. Testes

| Task | Setup                                                      | Ação                                                                                             | Esperado                                                                                                                                                        |
| ---- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1  | repositório git temporário e `.cursor/worktrees.json`      | abrir Worktree, `/worktree`, `/apply-worktree`, `/delete-worktree`, `/best-of-n`, trocar a pasta | checkout fora da pasta principal; a principal só muda no apply; a preparação lê as três chaves e no Unix corre a de Unix; a outra pasta não lista esse checkout |
| 1.2  | pasta sem `.git` na raiz e dois git em subpastas           | abrir Worktree, `/worktree` sem nome, `/worktree loja-api`                                       | lista os dois; sem nome não cria; com o nome cria o checkout desse repositório                                                                                  |
| 1.3  | manifesto e shell da faixa                                 | ler a faixa                                                                                      | sem `wa-worktree` nem `worktree.html`; `workbench.view.scm` na faixa                                                                                            |
| 2.1  | shell da faixa                                             | abrir Arquivos, Source Control e um arquivo                                                      | Arquivos e Source Control sem editor; abrir arquivo leva ao Visualizador                                                                                        |
| 3.1  | ficha com `files.icon` em `https://open-vsx.org`           | listar e buscar                                                                                  | o item traz a URL da imagem; a página não desenha a letra; marketplace da Microsoft não entra                                                                   |
| 4.1  | pasta escolhida pelo nome                                  | lançar a janela                                                                                  | o argumento é o caminho; o centro e o Ctrl+P dizem «Pesquisar arquivos por nome»; o rótulo Extension Development Host não entra                                 |
| 4.2  | zoom 1 e tamanho base                                      | Ctrl e +, Ctrl e - e Ctrl e 0                                                                    | o tamanho muda e 0 devolve o tamanho base                                                                                                                       |
| 5.1  | journal com chave, segredo, URL do túnel e texto de prompt | abrir Logs                                                                                       | o mais recente vem primeiro e esses quatro não aparecem                                                                                                         |
| 6.1  | contrato da barra                                          | ler a cor e o comando de Problemas                                                               | `#007ACC`, 22 px, e Problemas abre na metade da esquerda                                                                                                        |
| 7.1  | chat.html                                                  | ler o menu                                                                                       | os modos nascem fechados e cada um tem a linha de descrição                                                                                                     |
| 7.2  | fio com markdown, pensamento, plano, pergunta e ferramenta | renderizar                                                                                       | esses tipos entram; a barra é fina; o aviso tem a margem do compositor; o modelo marcado lista os parâmetros                                                    |
| 8.1  | pasta escolhida                                            | abrir Arquivos                                                                                   | a árvore é a do caminho; a barra do editor tem Open Changes e não tem recolhimento                                                                              |
| 9.1  | conta com chave                                            | abrir Detalhes                                                                                   | consumo ou «Não leu o consumo.»; link azul; volta Contas; Trocar e Apagar; a chave não está no documento                                                        |
| 10.1 | pasta da pessoa vazia                                      | Adicionar skill e Desligar                                                                       | o arquivo nasce na pasta; Desligar não apaga                                                                                                                    |
| 11.1 | serviço falso que devolve `ana` e `ana-empresa`            | conectar dois GitHub, desconectar um                                                             | duas linhas com usuário e Desconectar; a outra fica; token fora do documento e do log; `0600`                                                                   |
| 11.1 | serviço falso que recusa                                   | conectar                                                                                         | nada grava; a aba diz que o token não foi aceito                                                                                                                |
| 11.1 | duas contas do Cursor com conexões                         | Sair e Apagar                                                                                    | Sair tira da lista e da run; Apagar tira do arquivo                                                                                                             |
| 11.2 | lista falsa de repositórios                                | abrir os repositórios da conexão                                                                 | a aba lista os nomes lidos com o token dessa conexão                                                                                                            |
| 12.1 | página de Configurações                                    | ler a pesquisa                                                                                   | campo de pesquisa nos servidores e nos plugins, e pesquisa do marketplace                                                                                       |
| 12.2 | servidor com segredo e plugin baixado                      | remover cada um                                                                                  | o servidor sai com o segredo; a cópia do plugin sai e os servidores dele também; a pasta desta máquina fica                                                     |
| 12.3 | servidor falso por stdio e endereço que responde 401       | adicionar e ler                                                                                  | estado e ferramentas; precisa entrar; o comando não aparece                                                                                                     |
| 12.3 | servidor de autorização falso                              | Entrar e retorno com o código                                                                    | conectado; o acesso em `mcp.json` `0600`                                                                                                                        |
| 12.4 | catálogo falso e pasta com `.cursor-plugin/plugin.json`    | pesquisar e adicionar                                                                            | origem Marketplace; skills em Skills; servidores em MCP                                                                                                         |
| 12.5 | ligado e desligado na conta em uso, ligado na outra        | montar a run                                                                                     | só o ligado da conta em uso; nada de comando, endereço ou segredo no fio, no log ou no celular                                                                  |
| 13.1 | skill ligada, desligada e da pasta da pessoa               | criar a run e chamar a ferramenta                                                                | a ligada e a da pessoa entram; a desligada não; o prompt não traz a lista                                                                                       |
| 14.1 | markdown com cada elemento                                 | renderizar                                                                                       | `h1`–`h3`, `ol`, lista aninhada, caixas, `em`, `del`, `a`, `blockquote`, `hr`                                                                                   |
| 14.2 | `generateImage` com `filePath`                             | ler a linha e renderizar                                                                         | `<img>` com `/editor/imagem/<n>`; a escuta devolve o arquivo                                                                                                    |
| 14.3 | pergunta pendente                                          | escolher, Outro, Pular                                                                           | a ferramenta devolve a resposta; a pergunta mostra a resposta                                                                                                   |
| 14.4 | `createPlan` e `updateTodos`                               | renderizar e Construir                                                                           | estados certos; «1 de 3 tarefas»; envio em modo agente                                                                                                          |
| 14.5 | fio com pensamento                                         | ler chat.html e o fio                                                                            | botão que abre e fecha; o estado aberto sobrevive ao redesenho                                                                                                  |
| 14.6 | `edit` com `linesAdded`, `shell` com erro                  | ler as linhas                                                                                    | «Editou», `+3 −1`, falha em vermelho                                                                                                                            |
| 14.7 | run em curso com linhas novas na porta                     | pedir o documento do chat                                                                        | Trabalhando, passo atual e o texto novo; Parar cancela; a extensão atualiza sozinha                                                                             |
| 14.8 | chat.html e extension.js                                   | ler Copiar e citação                                                                             | Copiar vai para a área de transferência do editor; citação relativa abre na pasta                                                                               |

## 5. Riscos

- O workbench que a janela abre é o `out/` de `code-oss`. Mudar só o `.ts` não aparece. O `.js` correspondente muda junto. Os gits não se juntam.
- Sem ícone na ficha, a linha fica sem imagem. A letra não substitui.
- Checkout usa `git` local. Sem repositório, a lista fica vazia e não inventa nome.
- Conectar, listar repositórios, ler ferramentas, entrar e o marketplace usam rede. O teste injeta o serviço falso; a classe sem rede não valida, e a escuta liga a rede real.
- A ferramenta própria depende do servidor de callback do SDK. Sem resposta, a pergunta espera até a pessoa responder, pular ou parar a run.
- `SendOptions.on_delta` entrega `text-delta` / `thinking-delta` no inbox; `run.messages()` não repete assistant/thinking já streamados (só fecha a duração do pensamento). `coalesce` / `absorb` juntam pedaços e prefixos. A saída do shell em tempo real (`shell-tool-call-delta`) ainda não entra no fio; a linha de shell mostra o comando e o fim.

## 6. TBD

- nenhum
