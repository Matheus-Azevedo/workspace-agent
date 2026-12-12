# Code spec — `configuracoes-do-editor`

Rastreio: tasks `1.1`–`2.9`. Lei visual: `docs/design/editor.html`.

## 1. Código atual (lido)

- `src/workspace_agent/http.py` — `GET /` era a página de Configurações e Logs; o celular continua em `HomeListener`
- `src/workspace_agent/copy_store.py` — contas, perfil `browser/<id>/`, `mcp.json` e `repositorios.json` ao fechar
- `src/workspace_agent/folders.py` — `folders.json`, sem escolha pela aba do editor
- `src/workspace_agent/keys.py` — grava a conta ativa em `accounts.json` ou no legado `platform-key.json`
- `src/workspace_agent/phone.py` — `phone-secret.json` em modo `0600`
- `src/workspace_agent/shortcut.py` — `workspace-agent.desktop` na área de trabalho
- `src/workspace_agent/editor_shell.py` — a metade troca e o chat continua montado
- `editor-extension/extension.js` — a vista Configurações era o título, e Worktree era um título
- `Remote-Agent/code-oss/src/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.ts` — a faixa já termina em Configurações; o chat fica na barra auxiliar
- `docs/design/editor.html` — menu horizontal e o cartão de cada aba

## 2. ANTES / DEPOIS

**ANTES (`GET /`):** a página com as abas Configurações e Logs.
**DEPOIS:** uma página curta que diz que a janela é o editor. As rotas `/chave`, `/pastas`, `/celular`, `/tunel`, `/atalho` e `/logs` continuam a responder. A janela não as abre.

**ANTES (`editor-extension`):** Configurações mostra só o título.
**DEPOIS:** o webview do último ícone lista as oito abas e fala com `GET` e `POST /editor/configuracoes`. Escolher uma pasta pede ao workbench para abrir esse diretório. Worktree lista as árvores que o processo devolveu.

**ANTES:** não havia leitura pública das abas sem a chave.
**DEPOIS:** `editor_settings.py` monta o documento. A chave, o token e o segredo de MCP ficam de fora. O segredo do celular aparece na aba App, como o HTML. Tema e ícone vão para `editor/User/settings.json` e a extensão aplica esses valores no workbench. As skills vêm das pastas instaladas nesta máquina, não de uma lista fixa.

## 3. Arquivos impactados

| Path                                                                                              | Alteração                                                     |
| ------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| `src/workspace_agent/editor_settings.py`                                                          | criar — abas, gravação e o que a tela pode mostrar            |
| `src/workspace_agent/domain.py`                                                                   | editar — escolher a pasta e limpar a escolha ao retirar       |
| `src/workspace_agent/http.py`                                                                     | editar — `GET /` deixa de ser a tela; `/editor/configuracoes` |
| `src/workspace_agent/__main__.py`                                                                 | editar — entrega o endereço da escuta à janela                |
| `editor-extension/configuracoes.html`                                                             | criar — as abas, como no desenho                              |
| `editor-extension/extension.js`                                                                   | editar — a vista pede o documento ao processo                 |
| `tests/test_configuracoes.py`                                                                     | criar — um teste por cenário                                  |
| `tests/test_processo.py`, `tests/test_pastas.py`, `tests/test_modelos.py`, `tests/test_atalho.py` | editar — `GET /` não é mais a tela                            |

A galeria de extensões, o fio do chat, as skills na run e os comandos do editor não entram aqui.

## 4. Testes

| Task | Setup                                        | Ação                          | Esperado                                                                                                         |
| ---- | -------------------------------------------- | ----------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| 1.1  | duas pastas cadastradas                      | escolher a outra              | a lista marca a escolhida; Retirar e Escolher pasta existem                                                      |
| 1.2  | duas pastas, cada uma com arquivos e árvores | escolher a segunda            | Arquivos e Worktree mudam; o título é o nome                                                                     |
| 2.1  | —                                            | ler as abas                   | Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App, Área de trabalho                                 |
| 2.2  | duas contas                                  | clicar na que não está em uso | ela passa a estar em uso e a outra continua                                                                      |
| 2.2  | leitura do período                           | abrir Detalhes                | Auto e Composer, outros modelos, renovação, link em texto para cursor.com/dashboard, volta Contas, chave ausente |
| 2.2  | leitura falha                                | abrir Detalhes                | a página diz que não leu o consumo e o link fica; o Composer não entra                                           |
| 2.3  | tema de ícone Material                       | ler a prévia                  | pasta e TypeScript com ícone; None fica só com o nome                                                            |
| 2.3  | Product Icon Theme Default                   | trocar o ícone de arquivo     | o ícone do arquivo não muda por causa do tema de produto                                                         |
| 2.4  | túnel sem endereço                           | abrir App                     | endereço, segredo, túnel desligado, sem a chave                                                                  |
| 2.5  | —                                            | ler Área de trabalho          | o texto do lançador e Criar atalho                                                                               |
| 2.6  | GitHub da conta pessoal e outro da empresa   | abrir Repositórios na pessoal | GitHub conectada, GitLab sem conexão, sem a chave; o token da empresa não aparece                                |
| 2.6  | cookie no perfil                             | relogar                       | o mesmo `browser/<id>/` e o cookie continuam                                                                     |
| 2.6  | conta com token                              | sair                          | a conta sai da lista; token e perfil ficam                                                                       |
| 2.6  | conta com token                              | apagar                        | somem o perfil, o token e o servidor dessa conta                                                                 |
| 2.7  | servidores das duas contas                   | abrir MCP                     | a lista é a da conta em uso, sem segredo; a run chama só os ligados dela                                         |
| 2.8  | skills instaladas e a pasta da pessoa vazia  | desligar e adicionar          | o arquivo continua; a pasta vazia oferece Adicionar skill                                                        |
| 2.9  | troca de conta, pasta, segredo, skill e tema | gravar                        | JSON na raiz; chave e segredo em `0600`; o tema em `editor/`                                                     |
| —    | processo no ar                               | `GET /`                       | 200, sem o menu Configurações e Logs                                                                             |

## 5. Riscos

- A prévia do ícone pinta pasta e TypeScript no documento da aba. O workbench só troca o desenho quando o tema de ícone estiver instalado. Isso fica para `extensoes-do-editor`.
- `composer_allowed` impede a troca sem o sinal do período. O fio que mostra o Composer fica em `chat-do-editor`.
- As rotas antigas ainda desenham o formulário de antes. A janela aberta é o Code-OSS e não pede `GET /`.

## 6. TBD

- nenhum
