# Remote-Agent Máquina

Aplicativo local, não oficial, que abre uma run nova do Grok Build na pasta desta máquina. O app Android, no projeto irmão [`../cloud-agent`](../cloud-agent/README.md), fala com este runtime e dirige a run. A janela Code-OSS e o runtime Python sobem e encerram juntos. O celular continua cliente da mesma API. O modelo e os pontos ficam na tela Diretório local do app.

A chave fica neste runtime e não vai para o celular. O celular autentica com o segredo mostrado na seção Cabo e Wi-Fi. Em casa ele usa o endereço dessa seção. Fora de casa, com o túnel ligado, usa o endereço da seção Túnel. A bridge do SDK permanece em `127.0.0.1`. Fechar a janela grava o diretório desta cópia e encerra a janela e o runtime. Minimizar deixa os dois no ar.

A conversa já aberta no editor não entra neste canal. Remote Control, o app de iOS e o `/remote` ficam de fora.

Este repositório é público, licença Apache-2.0. O caderno está em [`docs/`](docs/README.md). Quem for implementar com IA começa por [`AGENTS.md`](AGENTS.md). O código entra numa change OpenSpec, em paralelo com o app.

## Rodar

Num clone novo, nesta pasta:

```sh
scripts/instalar
```

O script verifica cada passo e só instala o que falta. Correr de novo não estraga nada; `scripts/instalar --verificar` só mostra o estado. Os passos:

- Python 3.11 ou mais novo.
- Os pacotes do sistema `pkg-config`, `libx11-dev`, `libxkbfile-dev`, `libsecret-1-dev` e `libkrb5-dev` (mais `git` e `python3-venv`, se faltarem). Só este passo pede a senha de administrador, pelo diálogo do sistema (`pkexec`), e só se faltar algum pacote.
- O `.venv` e `pip install -e .` (com `uv pip` quando o `.venv` não tem `pip`).
- O `claude-agent-sdk` 0.2.195 vem nesse `pip install` e traz no wheel o binário do Claude Code (`claude_agent_sdk/_bundled/claude`, cerca de 300 MB); não há instalação à parte. `scripts/instalar` confere a versão do pacote e se o arquivo existe, sem executá-lo; se faltar, só avisa na nota do passo, e a run Claude não abre até o Claude Code nativo estar no `PATH`. A run Claude cobra pela API da Anthropic (créditos do Console), não pelo plano do claude.ai; o login do claude.ai está fora de escopo.
- O editor em `../code-oss`: o ramo `workspace-agent` de [`Matheus-Azevedo/vscode`](https://github.com/Matheus-Azevedo/vscode/tree/workspace-agent).
- O Node da `.nvmrc` desse clone (24.22.3), achado no nvm (`$NVM_DIR`) sem depender do `PATH`; sem nvm, o tarball oficial vai para `~/.local/share/workspace-agent/node/`.
- O `pnpm` 12.26.0 pelo `corepack` desse Node, `pnpm install --frozen-lockfile`, `pnpm run compile` e `pnpm run electron`.
- O atalho `workspace-agent.desktop` (passo `atalho`, o lançador do Início) na área de trabalho e em `~/.local/share/applications/`, os dois marcados como confiáveis. O ícone é `docs/design/icone.jpg`.

Depois, abra o Início pelo atalho ou com `scripts/abrir-janela`; `scripts/abrir-janela --espaco <id>` abre um espaço direto:

```sh
scripts/abrir-janela
```

Sem argumento o script abre o Início; sem `--espaco` e sem `--inicio` o processo sai com erro de uso (código 2). O runtime lança o Electron já compilado em `../code-oss/.build/electron/code-oss`, sem precisar de `node` no `PATH`; um `code-oss` no `PATH` fica só como alternativa. A escuta sobe antes da janela. Se já houver um processo deste repositório na porta `8765`, ele encerra esse processo e abre de novo, com o código atual. A saída fica em `~/.local/share/workspace-agent/abrir-janela.log`, sem chave, segredo, token nem endereço do túnel; se a janela não abrir, aparece uma notificação com esse caminho. Fechar a janela grava o diretório e encerra a janela e o runtime. Minimizar, ou deixar a janela atrás de outra, mantém os dois no ar. O computador precisa continuar ligado enquanto o celular for falar com esta máquina.

No Início, o botão Instalar usa o mesmo script. Pergunta antes de mexer, mostra cada passo e o resultado, e pode ser repetido. Com o aplicativo aberto, as dependências, a compilação e o Electron do editor só são verificados: se faltarem, feche o aplicativo e corra `scripts/instalar` no terminal.

Os testes usam o mesmo ambiente, sem rede e sem baixar o `cloudflared`:

```sh
.venv/bin/python -m pip install -e ".[test]"   # ou: uv pip install --python .venv/bin/python -e ".[test]"
.venv/bin/pytest
```

## Recursos

## Espaços

Um espaço é uma unidade isolada: nome, conta, diretórios (o primeiro é a raiz principal) e dados próprios (MCP, plugins, repositórios, skills, worktrees, conversas e `editor/`) em `espacos/<id>/`. Contas, `browser/` e `pessoal/` ficam na raiz da máquina. Cada espaço tem um runtime e uma janela Code-OSS. O **Início** é a janela que lista e cria espaços, contas, lançadores, a seção Celular e os «Dados da versão anterior» (a migração move os arquivos antigos para `migracao-<data>/`; nenhum espaço nasce sozinho). O **guia** (`python -m workspace_agent.guia`) é um por máquina, dono da porta 8765, do segredo do celular e do túnel: encaminha as rotas do celular ao espaço certo e sobe o runtime sem janela quando o espaço está fechado. Decisões no [ADR-006](docs/adr/ADR-006-espacos.md); desenho em [Arquitetura](docs/03-arquitetura-e-stack.md).

## Recursos (janela de um espaço)

A janela aberta é o Code-OSS, no mesmo tempo de vida do runtime. A faixa mostra Arquivos, Visualizador, Source Control, Terminal, Logs, Extensões e Configurações. A metade da esquerda mostra um painel inteiro por vez. Arquivos e Source Control não dividem a metade com o editor: abrir um arquivo leva ao Visualizador, que mostra só as abas abertas, ou a marca vazia do editor quando não há arquivo. Source Control é a nativa do Code-OSS, com branch, commit, alterações e o menu do Git. A worktree do Cursor fica no chat: `/worktree`, `/apply-worktree`, `/delete-worktree` e `/best-of-n`, com a pasta principal intocada até a pessoa trazer o resultado. Com vários repositórios na pasta, `/worktree` pede o nome. A metade do chat fica ao lado, na mesma largura. Configurações é o último ícone, com as abas Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App e Área de trabalho. Até o primeiro dado chegar, a aba mostra um indicador de carregamento. O tema escolhido em Temas é o que a janela abre de novo; Dark+ é o de partida. Detalhes da conta lê o consumo do período na conta do Cursor: plano, preço, renovação, a percentagem do primeiro balde de modelos e dos outros, e o uso sob demanda quando há limite. `GET /` não é mais essa tela. O texto do chat das conversas deste processo já está na metade do editor, com markdown, imagem, pergunta, plano e ferramentas. A metade Extensões consulta o Open VSX e grava a cópia em `editor/extensions`, sem o marketplace da Microsoft. A run recebe as skills ligadas e os servidores MCP ligados da conta em uso. A escuta da pergunta no celular e os comandos do editor continuam em `skills-na-run` e `comandos-do-editor`.

**Configurações**, nesta ordem:

- **Chave.** A chave da conta, no formato `crsr_`, é confirmada antes de gravar e fica só neste computador. Sem ela, uma run local não começa. O app, na tela Diretório local, lista os modelos e os pontos dessa conta. Auto é o padrão. A run local usa a escolha gravada por lá.
- **Cabo e Wi-Fi**, na aba App. Mostra o endereço desta máquina na rede da casa e o segredo gerado aqui. O app copia os dois. No Wi-Fi, o endereço no app leva `http://`. Gerar outro segredo invalida o anterior na hora.
- **Túnel**, na aba App. Começa desligado. Ligar abre um caminho de saída para o celular fora de casa, sem conta e sem porta no roteador, e mostra o endereço de fora com Copiar endereço. Desligar túnel fecha esse caminho; a escuta da casa continua. A seção também confere o `cloudflared` e, com confirmação, instala o binário oficial em `~/.local/bin`.
- **Área de trabalho.** O botão Instalar verifica e instala o que este computador precisa para abrir o workspace-agent, e cria o atalho na área de trabalho e no menu de aplicações.
- **Pastas.** A pessoa escolhe um diretório deste computador. O app só lê os nomes, para abrir uma run numa pasta já cadastrada.

**Logs** lista o que o processo fez, o mais recente primeiro, com hora, parte, retorno e, quando a run responde, a resposta numa linha só. A lista cresce quando chega um registro, sem recarregar a página. Erro fica marcado. A lista não traz a chave, o segredo, o endereço público do túnel nem o texto do prompt. Não dá para continuar a conversa por essa aba. Trocar de aba carrega a outra página.

O celular, com o segredo, lista as pastas, abre uma run, acompanha a resposta, manda outra mensagem no mesmo agente ou cancela. Uma mensagem na mesma conversa, com a run em curso, entra nessa run. Outra conversa (ou outro `POST /runs`) pode abrir outra run ao mesmo tempo. Cancelar só vale depois de o SDK confirmar. A run que falha mostra o motivo no chat, e a conexão caída aparece como «Reconectando…». A run stdio MCP leva o ambiente da sessão gráfica do processo. No editor ela fica salva e, quando o processo sobe de novo, a continuação usa o mesmo agente. A run usa as skills ligadas na aba Skills. A pergunta com alternativas segura a run no chat. A escuta que entrega essa pergunta ao celular está em `openspec/changes/skills-na-run/`. A tela das opções fica no app, na change `pergunta-na-conversa`. A janela mostra esse fio. O produto passa a ser um editor de código integrado a este app. O processo continua o runtime. O contrato visual é `docs/design/editor.html` e a implementação segue esse arquivo à risca. A change `ide` foi repartida, sem corte, em `openspec/changes/janela-do-editor/`, `configuracoes-do-editor/`, `aplicativo-unico/`, `chat-do-editor/` e `extensoes-do-editor/`. `aplicativo-unico` já pôs a janela e o runtime no mesmo aplicativo. `chat-do-editor` já pôs o chat das conversas nascidas neste processo: abas, histórico, modos, modelos, `steer` com a run em curso, Parar, e `resume` quando o processo sobe de novo. O desenho permanece e o celular continua na mesma API. `extensoes-do-editor` já pôs a busca no Open VSX. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`. Os dados dessa cópia ficam em `~/.local/share/workspace-agent`, ou em `$XDG_DATA_HOME/workspace-agent`: o processo grava contas, pastas, modelo, segredo, tokens, MCP com a conta que entrou em cada servidor, skills ligadas e as conversas; o Code-OSS usa o subdiretório `editor/`; cada conta tem o perfil de navegador em `browser/<id>/`. A run chama só os servidores MCP ligados da conta em uso e abre site nesse perfil. Fora do Cursor. Nela o celular alcança as conversas nascidas neste processo, a pessoa troca de conta do Cursor sem sair da outra, os detalhes da conta mostram o consumo do período e abrem a conta em cursor.com, cada conversa fica na pasta e na conta em que nasceu, o chat mostra os tipos de mensagem do Cursor, a barra do fio é a do Cursor, e, quando os outros modelos esgotam, o chat troca para o Composer. A barra de título tem a busca no centro e os controles da janela à direita, o tema de ícone de arquivo pinta a lista, e a galeria de extensões é o Open VSX. O marketplace da Microsoft fica de fora. Uma extensão da comunidade que já está no Cursor ou no VS Code entra de novo por esse registro ou pelo `.vsix` desta máquina. A change `conversa-na-janela` descreveu esse agente na janela pequena e foi retirada.

## Em inglês

Unofficial local application that starts a new Grok Build run in a folder on this computer. Set up a fresh clone with `scripts/instalar` (it checks every step and installs only what is missing), then run `scripts/abrir-janela` or the desktop shortcut. The runtime launches the built Electron from `../code-oss` directly, so `node` does not need to be on the session `PATH`. The Code-OSS window and the Python runtime start and stop together. Minimize leaves both up. Closing the window saves this copy's directory and stops both. The phone keeps the same API. The activity bar is Files, Viewer, Source Control, Terminal, Logs, Extensions and Settings. Files and Source Control fill the left half. Opening a file switches that half to the Viewer, which shows only the open editors, or the empty editor mark when none is open. Source Control is the native Code-OSS Git view. Worktree commands stay in the chat: `/worktree`, `/apply-worktree`, `/delete-worktree` and `/best-of-n`. Settings live on the last activity-bar icon and show a loading mark until the first payload arrives. The theme chosen under Themes is the one the window opens with. Account details read the Cursor billing period: plan, price, renewal, model-bucket percentages and on-demand spend when a limit exists. `GET /` is no longer that screen. Settings cover the platform API key, the account model list, the home address and phone secret, an outbound tunnel (on, off, its public address and the `cloudflared` install), an Install button that repairs this computer and writes the desktop and menu shortcuts, and the folder list. Logs grow as each record arrives. At home the phone uses the LAN address, with `http://`. Away from home, with the tunnel on, it uses the tunnel address. The Android app talks only to this process and directs the run. The platform key stays here. An editor chat already open on the computer stays on that computer. The run loads the skills that are turned on. A question with options holds the local run in the editor chat. The phone screen for that question is `openspec/changes/pergunta-na-conversa/` in the app. The workspace API that delivers it to the phone is `openspec/changes/skills-na-run/`. The product becomes a code editor integrated with this phone app. The process stays the runtime. The planned editor is `docs/design/editor.html`, split into `openspec/changes/janela-do-editor/`, `configuracoes-do-editor/`, `aplicativo-unico/`, `chat-do-editor/` and `extensoes-do-editor/`. `aplicativo-unico` already ships the window and the runtime in one application. `chat-do-editor` already ships the chat of conversations born in this process: tabs, history, modes, models, steer while a run is in progress, stop, and resume after the process starts again. The drawing stays and the phone keeps the same API. `extensoes-do-editor` already points the extension search at Open VSX and keeps the Microsoft marketplace out. This copy stores its data in `~/.local/share/workspace-agent` (or `$XDG_DATA_HOME/workspace-agent`): the process owns accounts, folders, the model, the phone secret, host tokens, MCP servers each tied to the account that signed in, skill switches and conversations; Code-OSS uses the `editor/` subdirectory; each account has its own browser profile at `browser/<id>/`. A run calls only the enabled MCP servers of the account in use and opens sites in that profile. That directory is not Cursor's. Account details show the period usage and open the account on cursor.com. When the other models are exhausted, the chat switches to Composer. The chat scrollbar matches Cursor's. The full text of the former `ide` change is in `openspec/changes/archive/2026-12-09-ide/`. No connection to iOS Remote Control.

## Documentos

| Documento                                          | Conteúdo                                            |
| -------------------------------------------------- | --------------------------------------------------- |
| [Visão e escopo](docs/01-visao-e-escopo.md)        | O que o processo é                                  |
| [Requisitos](docs/02-requisitos.md)                | O que a primeira versão faz                         |
| [Arquitetura](docs/03-arquitetura-e-stack.md)      | SDK, rede e camadas                                 |
| [Convenções](docs/CONVENCOES-APP.md)               | Regras para o código                                |
| [ADR-001](docs/adr/ADR-001-processo-python-sdk.md) | Python, `cursor-sdk` e janela sem barra de endereço |
| [ADR-002](docs/adr/ADR-002-rede-e-segredo.md)      | Bridge em loopback e segredo para o celular         |
| [ADR-003](docs/adr/ADR-003-tunel-de-saida.md)      | Túnel de saída para o celular fora de casa          |
| [ADR-004](docs/adr/ADR-004-aplicativo-unico.md)    | Janela e runtime no mesmo aplicativo                |
