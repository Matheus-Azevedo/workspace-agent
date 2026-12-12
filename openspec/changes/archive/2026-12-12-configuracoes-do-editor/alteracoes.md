# Alterações durante a construção

## 2026-12-12 — Skills instaladas e o tema no workbench

A aba Skills lê as pastas desta máquina, sem o catálogo fixo do desenho. O editor vem de `~/.cursor/skills-cursor`. Cada plugin vem de `~/.cursor/plugins/cache`. O agente vem de `~/.agents/skills`. A pasta da pessoa continua só o que ela adiciona, em `skills.json`, e começa vazia. A cópia `v1` do mesmo plugin não entra. O texto da skill não entra no documento: só o nome e a linha do que faz. Desligar não apaga o arquivo.

A escolha de tema e de ícone de arquivo grava `editor/User/settings.json` e a extensão aplica `workbench.iconTheme` e `workbench.colorTheme` no workbench. A lista, a aba aberta e a busca passam a usar o tema que o Code-OSS já tem. Material Icon Theme e VSCode Icons pintam quando a extensão está instalada. Essa instalação continua em `extensoes-do-editor`.

As rotas `/chave`, `/pastas`, `/celular`, `/tunel`, `/atalho` e `/logs` continuam a responder. Nenhuma change seguinte as retira, e os testes das changes anteriores dependem delas. A janela não as abre.

## 2026-12-12 — A tela sai de `GET /`, as rotas antigas ficam

`GET /` deixou de desenhar Configurações e Logs. As oito abas ficam no último ícone da faixa e gravam no diretório desta cópia.

As rotas `/chave`, `/pastas`, `/celular`, `/tunel`, `/atalho` e `/logs` continuam a responder. O processo segue dono dessas ações, e as changes anteriores já as testam por aí. A janela não abre essas rotas.

A aba App mostra o segredo do celular, como `docs/design/editor.html` e o cenário dessa aba. A chave da plataforma, o token e o segredo de MCP não entram na tela nem no log.

A prévia do ícone de arquivo pinta a pasta e o TypeScript no documento da aba. O desenho no workbench, na aba aberta e na busca depende do tema instalado, que fica em `extensoes-do-editor`. A troca para o Composer, sem o sinal do período, fica bloqueada por `composer_allowed`. O fio que mostra essa troca fica em `chat-do-editor`.
