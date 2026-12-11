# Alterações — `janela-do-editor`

## 2026-12-10

A barra de título e a faixa de ícones passam a ser as do Code-OSS. Minimizar, maximizar e fechar são os controles dessa janela. Fechar grava o diretório e encerra o processo. Minimizar deixa o processo no ar. A busca no centro é o command center. A faixa é a activity bar do Dark+, com as vistas da extensão. O fork do workbench não entra: a maquete esconde o corpo e deixa o título porque é uma janela desenhada na página, e isso seria outro produto. Cores, zoom, painéis e comandos continuam em `editor_shell.py` e em `editor-extension/`. `editor.html` continua a lei dos painéis. Onde o controle da janela do sistema contradiz a maquete, vale a janela do Code-OSS.

## 2026-12-10 — código do workbench

A casca igual ao desenho precisa do código do workbench. O clone raso de `microsoft/vscode`, commit `689f4929`, está em `Remote-Agent/code-oss`, fora do git deste repositório. Nesse código o nome do programa é `workspace-agent`. A barra de título tem 38 pixels, com o nome e a pasta à esquerda e o texto «Pesquisar arquivos por nome» no centro. O menu clássico começa oculto. A faixa continua a activity bar de 48 pixels e `#333333`, com o ícone inativo a 50%. A barra de status continua `#007ACC` com 22 pixels. O código fica guardado no ramo `workspace-agent` de `Matheus-Azevedo/vscode`. Compilado com Node 24.22.3 e `pnpm` 12.26.0, ele é o que o comando `code-oss` sobe, com `--no-sandbox`. O conteúdo do chat e dos painéis continua nas changes seguintes.

## 2026-12-10 — duas metades fixas

A faixa e as duas metades passaram a existir nesse workbench. A faixa mostra só Arquivos, Worktree, Terminal, Logs, Extensões e, no fim, Configurações. A metade da esquerda troca o painel. A metade do chat fica ao lado, na mesma largura, e não sai: não há botão de esconder nem de maximizar, e o divisor entre as duas não arrasta. Boas-vindas, Copilot, Agents, Sign In e o marketplace da Microsoft continuam fora. O texto do chat, as telas de Configurações e a galeria Open VSX continuam em `chat-do-editor`, `configuracoes-do-editor` e `extensoes-do-editor`.

## 2026-12-10 — listagem de Arquivos

Em Arquivos, a listagem recolhe e volta. O ícone fica na barra do editor, imediatamente antes de Open Changes, com o mesmo desenho dos outros ícones dessa barra: o painel `layout-sidebar-left`, 16 pixels, a mesma cor. O primeiro clique esconde a listagem e o editor ocupa a metade da esquerda. O segundo clique devolve a listagem na largura de antes. O chat continua na mesma largura. Worktree, Terminal, Logs, Extensões e Configurações não usam esse recolhimento.
