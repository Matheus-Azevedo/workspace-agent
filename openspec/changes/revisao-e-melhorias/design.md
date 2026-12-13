## Context

`docs/design/editor.html` é a lei visual. O caderno em `docs/design/README.md` e a spec `janela-do-editor` já fecham o painel Worktree: é a worktree do Cursor na pasta escolhida, não as duas linhas fictícias do HTML. A galeria em `extensoes-do-editor` consulta o Open VSX. A listagem de Arquivos recolhe e volta por um ícone na barra do editor, antes de Open Changes. A janela aberta é o que conta. Um controle que só existe em `src/`, em `editor-extension/` ou num teste, e que a janela não mostra, falta.

Três faltas já estão nomeadas, antes de percorrer o resto da maquete. A revisão que se segue acrescenta o que a janela divergir, na hora, nesta change. `skills-na-run` e `comandos-do-editor` continuam nas changes delas.

## Goals / Non-Goals

**Goals:**

- Fazer a Worktree da faixa ser a worktree do Cursor na pasta escolhida.
- Guardar a largura que a pessoa deixou na aba de Arquivos.
- Mostrar, em cada extensão, o ícone da ficha dessa extensão no Open VSX.
- Registrar na spec e em `tasks.md` cada falta vista na janela, no momento em que aparece.

**Non-Goals:**

- Alterar `docs/design/editor.html`.
- Tratar `loja-api` e `loja-api-health` como rótulo fixo ou como o painel Worktree.
- Incluir a Agents Window do Cursor, o chat já aberto no Cursor, Remote Control, a nuvem do SDK, Bitbucket, Azure, o marketplace da Microsoft, Copilot, Agents ou a conta Microsoft.
- Mover para cá a escuta de `skills-na-run` ou a lista de `comandos-do-editor`.
- Juntar as árvores git de `workspace-agent` e `Remote-Agent/code-oss`.
- Enviar a chave da plataforma ao celular ou ao log. A bridge continua em `127.0.0.1`.

## Decisions

### A Worktree da faixa é a do Cursor

O painel abre na metade da esquerda, no ícone Worktree. É um checkout git isolado da pasta escolhida. A pasta principal permanece intocada até a pessoa trazer o resultado. No chat do editor, `/worktree` continua a conversa nesse checkout, `/apply-worktree` traz as alterações para a pasta principal, `/delete-worktree` remove o checkout e `/best-of-n` dá um checkout a cada modelo, sem disparar a run. A preparação lê `.cursor/worktrees.json`, nas chaves `setup-worktree`, `setup-worktree-unix` e `setup-worktree-windows`. Trocar a pasta em Configurações mostra só as worktrees dessa pasta. As duas linhas do HTML são dados fictícios. Uma lista de dois nomes não cumpre o painel. A Agents Window do Cursor fica de fora.

### A listagem de Arquivos guarda a largura

A aba lateral de Arquivos é a listagem em que a pessoa vê os arquivos. A borda dessa aba se arrasta. A largura deixada permanece ao sair para outro painel da faixa e voltar, ao recolher e abrir a listagem, e ao fechar e reabrir a janela. Recolher não descarta o valor guardado: ao voltar, a aba abre no tamanho escolhido. Voltar à largura inicial é falta.

### O ícone é o da ficha no Open VSX

Cada item em Instaladas, em Recomendadas e na busca mostra o ícone da ficha dessa extensão no Open VSX, o mesmo que a galeria mostra. O nome, uma linha e o estado Ativa ou o botão Instalar continuam. Uma marca geométrica, uma letra ou um placeholder não cumpre o ícone. A busca continua em `https://open-vsx.org`. `marketplace.visualstudio.com` não aparece. A lista não lê sozinha `~/.cursor/extensions` nem `~/.vscode/extensions`.

### Várias contas de repositório

`repositorios.json` guarda uma conexão por conta do Cursor, serviço e usuário. Conectar pergunta ao serviço quem é o dono do token (`api.github.com/user`, `gitlab.com/api/v4/user`). O mesmo usuário troca o token; outro usuário entra ao lado. A lista mostra uma linha `.account` por conexão e, no fim de cada serviço, a linha para conectar mais uma. Os repositórios de cada conexão são lidos sob pedido com o token dela e não ficam no disco. Sair tira a conta e, com ela, as conexões da lista e da run; o registro fica para o relogin, como já fica nas conversas. Apagar remove. GitLab é o `gitlab.com`.

### MCP e plugins

`mcp.json` guarda, por conta, o nome, o tipo, o comando com as variáveis ou o endereço com o cabeçalho, o acesso do login e o interruptor. O arquivo fica em `0600` quando há segredo, variável, cabeçalho ou acesso. O estado e o número de ferramentas vêm do próprio servidor: `initialize` e `tools/list` por stdio ou por HTTP. O endereço que responde 401 fica em precisa entrar. Entrar segue o login OAuth do MCP (metadados do recurso e do servidor de autorização, registro do cliente, PKCE), abre a página no perfil `browser/<id>` da conta em uso e recebe o retorno na escuta local. O plugin é uma pasta com `.cursor-plugin/plugin.json`: do marketplace (`cursor/plugins`, pesquisado pelo `marketplace.json`), de um repositório git clonado ou de uma pasta desta máquina. As skills do plugin entram em Skills e os servidores dele entram em MCP com o alcance Plugin. Remover apaga o registro; a cópia baixada sai, a pasta desta máquina fica. A run recebe `mcp_servers` com os servidores ligados da conta em uso, na criação, na retomada e em cada envio.

### Skills e pergunta na run

O SDK local não filtra skill por skill e, sem `setting_sources`, não descobre nenhuma. A run recebe uma ferramenta própria do processo (`custom_tools`) que lista as skills ligadas e lê o `SKILL.md` de cada uma. O interruptor é lido de `skills.json` quando a ferramenta responde; a desligada não aparece e não é lida. O prompt não leva a lista. O SDK local recusa a pergunta interativa nativa, por isso a pergunta com alternativas também é uma ferramenta própria: a run fica parada até a pessoa responder no chat, e a resposta volta como o resultado da ferramenta. A entrega dessa pergunta ao celular continua em `skills-na-run`.

### Fio do chat

Com a run em curso, `on_delta` põe cada pedaço no inbox da porta e avisa `Runs.changes`. A metade do chat segura um long-poll (`wait=1`) com a revisão que mostra; a escuta acorda nesse aviso, puxa as linhas e devolve só os blocos do fio que mudaram depois dessa revisão. Revisão desconhecida recebe o fio inteiro. O webview guarda os blocos e troca só o sufixo, uma vez por frame; o pensamento aberto continua aberto. Não usa WebSocket nem SSE: na mesma máquina a ida e volta custa menos de 1 ms, e o custo estava em recalcular e redesenhar o fio inteiro. As linhas leem o formato do SDK: `result.value` para diff e imagem, `createPlan` e `updateTodos` para o plano. A imagem é servida pela escuta local a partir do arquivo gerado. Construir envia o plano em modo Agente. Copiar usa a área de transferência do editor, e a citação relativa abre a partir da pasta escolhida.

### Instalar na Área de trabalho

O atalho gravado estava certo e não abria nada. O `Exec` corria `scripts/abrir-janela`, o runtime achava `~/.local/bin/code-oss` (um wrapper feito à mão) e esse chamava `../code-oss/scripts/code.sh`, que usa `node` só para ler `applicationName` do `product.json`. O `node` vem do nvm, carregado só no `.bashrc`; a sessão gráfica não o tem. O `code.sh` morria, a janela (`--wait`) terminava, o runtime encerrava junto, e com `Terminal=false` o erro perdia-se. Quem clona o projeto também não tem o wrapper.

- **Arranque sem `node`.** `window.py` procura primeiro o Electron já compilado em `../code-oss/.build/electron/code-oss` (ou em `$WORKSPACE_AGENT_CODE_OSS`) e lança-o direto, com `cwd` na raiz do code-oss, o argumento `.`, `--disable-extension=vscode.vscode-api-tests`, `--no-sandbox`, os argumentos que já passava e as variáveis que o `code.sh` exporta (`NODE_ENV=development`, `VSCODE_DEV=1`, `VSCODE_CLI=1`, `ELECTRON_ENABLE_STACK_DUMPING=1`, `ELECTRON_ENABLE_LOGGING=1`), sem `ELECTRON_RUN_AS_NODE`. O `code-oss` no `PATH` fica como alternativa. Se nenhum dos dois existir, o runtime regista a falha e sai com código diferente de zero, em vez de ficar no ar sem janela.
- **Nunca em silêncio.** `scripts/abrir-janela` grava a saída do runtime e da janela em `~/.local/share/workspace-agent/abrir-janela.log` (ou `$XDG_DATA_HOME/workspace-agent/`), com `crsr_…`, `wsa_…`, `Bearer …` e o endereço `trycloudflare.com` trocados por `***`. Se o ambiente faltar ou o runtime sair com erro, mostra uma notificação (`notify-send`) com o caminho do log.
- **Um script.** `scripts/instalar` (bash) tem os passos `python`, `sistema`, `venv`, `pacote`, `code-oss`, `node`, `pnpm`, `dependencias`, `compilar`, `electron` e `atalho`. Cada passo verifica primeiro e só faz o que falta; correr de novo não estraga nada. O progresso sai em linhas `::passo <id> <estado> <texto>` (`inicio`, `ok` = já estava feito, `feito`, `falta`, `falhou`) entre a saída normal. Opções: `--app` (o modo do botão), `--verificar` (só verifica), `--passos a,b` (só esses) e `--lista` (os passos, para o runtime e o teste conferirem que são os mesmos).
- **Node, pnpm e corepack sem o `PATH` da sessão.** A versão é a do `../code-oss/.nvmrc`. O script procura `$NVM_DIR/versions/node/v<versão>/bin` (por omissão `~/.nvm`), depois `~/.local/share/workspace-agent/node/v<versão>/bin`, depois um `node` no `PATH` com a mesma versão. Se faltar, instala com o nvm quando ele existe; senão baixa o tarball oficial de `nodejs.org`, confere o `SHASUMS256.txt` e extrai para essa pasta. O `pnpm` é o do `packageManager` do code-oss, via `corepack` desse Node (`corepack enable pnpm` e `corepack install`).
- **Senha de administrador.** Só o passo `sistema` a pede, e só se faltar um pacote: `pkg-config`, `libx11-dev`, `libxkbfile-dev`, `libsecret-1-dev`, `libkrb5-dev`, mais `git` se faltar e `python3-venv` se o `.venv` ainda não existir e o Python não tiver `ensurepip`. Instala com `pkexec apt-get install -y` (o diálogo do sistema pede a senha; o modal nunca pede). Sem `pkexec`, num terminal, usa `sudo`.
- **`pip` ausente.** Um `.venv` criado com `uv` não tem `pip`. O passo `pacote` usa `.venv/bin/python -m pip` quando existe e `uv pip install --python .venv/bin/python` quando não.
- **Recompilar com o editor aberto.** `pnpm install` e `compile` mexem no `out/` e no `node_modules` que a janela atual usa. Com `--app`, `dependencias`, `compilar` e `electron` só verificam; se faltarem, o passo falha com «Feche o workspace-agent e corra scripts/instalar no terminal.». O `code-oss` em outro ramo também falha com o que fazer; o script não troca o ramo de ninguém.
- **Atalhos.** O passo `atalho` chama `python -m workspace_agent.shortcut`, que grava `workspace-agent.desktop` na área de trabalho e em `~/.local/share/applications/` (ou `$XDG_DATA_HOME/applications`), marca os dois como confiáveis (`gio set … metadata::trusted true`) e deixa `scripts/abrir-janela` executável. Os dois iguais ao esperado contam como já feitos.
- **O botão.** A aba diz o que o botão faz e o documento traz os passos (`desktop.steps`, com `admin`). Clicar abre o modal só no webview: a pergunta e a lista, sem pedido ao runtime. Não fecha o modal e não envia nada. Sim envia `{action: "install"}`; `installer.py` corre `scripts/instalar --app` em segundo plano, lê as linhas `::passo` e guarda o estado de cada passo (a fazer, a correr, feito, já estava feito, falhou), as últimas linhas da saída e o resultado. Enquanto corre, o documento leva `pending: true` e a `SettingsPage` volta a pedir `/editor/configuracoes`, como já faz para MCP e plugins. Um segundo Sim com a instalação a correr não começa outra. A falha diz o passo e o texto que o script deu. A saída completa fica em `instalar.log`, na pasta desta cópia, com os mesmos segredos trocados por `***`.
- **Primeira instalação.** O botão vive dentro do app, que só abre com `.venv` e editor compilado. A pessoa corre `scripts/instalar` no terminal na primeira vez; o README manda isso.

### A página antiga sai da escuta local

A `Listener` (127.0.0.1, porta livre) servia uma página HTML antes da janela. Nada da extensão a chama: só os testes. Saem as rotas `GET /retirar`, `/logs`, `/logs/novos`, `/chave`, `/celular`, `/tunel`, `/base.css`, `GET` e `POST /pulso`, `POST /pastas/escolher`, `/pastas`, `/pastas/retirar`, `/chave`, `/chave/apagar`, `/celular/gerar`, `/tunel/ligar`, `/tunel/desligar`, `/chave/modelo`, `/chave/modelos`, `/atalho` e `/tunel/instalar`, e as funções que só as desenhavam (`render_*`, `logs_after`, `design_stylesheet`, `Listener._view`, o pulso e os campos do atalho). `/pulso` só era aberto pelo script da página antiga; sem ele, `window_left()` nunca ficava verdadeiro, e sai junto. `GET /` continua com a resposta mínima. Ficam `/editor/chat`, `/editor/extensoes`, `/editor/imagem/<n>`, `/editor/logs`, `/editor/configuracoes`, `/editor/transcribe`, `/mcp/retorno` e `/aplicativo/fechar`. A `HomeListener` (a API do celular em `0.0.0.0:8765`) não muda.

Pasta, chave e modelo já vivem na janela: Pastas (`pickFolder`, `selectFolder`, `removeFolder`), Conta (`addAccount`, `replaceKey`, `clearKey`) e o modelo no chat. A página antiga conferia a chave na conta antes de gravar; a aba Conta grava sem essa conferência, como já fazia antes desta tarefa.

### Desligar túnel e Instalar cloudflared na aba App

A página antiga tinha três coisas do túnel que a aba App não tinha. A terceira é o endereço de fora: a aba dizia «ligue o túnel e use o endereço de lá» e não o mostrava, e o ADR-003 pede que o endereço apareça ao ligar. O documento passa a levar `app.tunnelAddress` e `app.tunnelDown`; a aba mostra o endereço só leitura com Copiar endereço, ou o aviso de que o caminho de fora caiu. O endereço continua fora do log.

- `tunnelOff` chama `Tunnel.disconnect()`, como fazia `POST /tunel/desligar`. A aba mostra Desligar túnel no lugar de Ligar túnel quando o túnel está ligado. A escuta da casa continua.
- `tunnelInstall` só baixa depois de Verificar cloudflared dizer que falta. A aba mostra Instalar cloudflared nesse caso; o clique abre o mesmo modal com «Instalar o cloudflared?» e Não/Sim. Sim corre o instalador do `Tunnel` (`Tunnel.install`, o binário oficial em `~/.local/bin`) em segundo plano e depois `Tunnel.check()`. Não usa `perform_install`, que segura o lock do túnel durante o download e travaria a leitura da aba. O documento leva `app.cloudflared` (`unknown`, `present`, `missing`, `installing`, `failed`) e `pending` enquanto baixa. `tunnel.py` não muda.

### O desenho e o rótulo do botão

`docs/design/editor.html` e `docs/design/configuracoes.html` ainda mostram «Criar atalho». O desenho é a lei visual e não muda nesta tarefa; o rótulo «Instalar» e o modal são pedido explícito e divergem dele só nesse texto. O modal segue as peças que `configuracoes.html` já tem (`.mcp-form`, `.mcp-dot`, `.acao`, `.novo`, `.hint`, `.giro`) e a máscara de `.screen.scrim` de `docs/design/base.css`. As specs vivas `openspec/specs/atalho/` e `configuracoes-do-editor/` e as changes arquivadas também citam o rótulo antigo; as vivas mudam no `/opsx-sync` do arquivo, as arquivadas ficam como registo.

### A revisão entra na hora

Cada falta vista na janela vira um cenário nesta spec e uma tarefa em `tasks.md`, e a issue espelha o arquivo. As três tarefas iniciais recebem o que a janela fez, sem segunda tarefa para o mesmo contrato. Sobra da janela e o que está fora ficam no relatório e não viram tarefa.

## Risks / Trade-offs

- A spec viva de `janela-do-editor` já pede a worktree do Cursor. Esta change não a reescreve: guarda o que a janela ainda não faz, para a implementação seguinte.
- O ícone do Open VSX depende da ficha publicada. Sem ícone na ficha, a janela não inventa um. O ícone genérico de hoje não substitui o da ficha.
- Percorrer a maquete pode acrescentar tarefas. As três iniciais permanecem e ganham a anotação do que a janela fez.
- Instalar mexe no sistema (pacotes com `pkexec`, Node, `pip`). O modal pergunta antes, o script só faz o que falta e o teste corre o script numa pasta falsa, sem rede e sem `pkexec`.
- Com `--app`, um editor sem compilar não se conserta pelo botão. O modal diz para fechar e correr o script no terminal.
- `ELECTRON_ENABLE_LOGGING` põe o log do Electron no `abrir-janela.log`. A troca por `***` cobre os formatos conhecidos (`crsr_`, `wsa_`, `Bearer`, `trycloudflare.com`); um segredo noutro formato não é reconhecido.
