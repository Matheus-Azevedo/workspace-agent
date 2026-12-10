# Alterações — `janela-do-editor`

## 2026-12-10

A barra de título e a faixa de ícones passam a ser as do Code-OSS. Minimizar, maximizar e fechar são os controles dessa janela. Fechar grava o diretório e encerra o processo. Minimizar deixa o processo no ar. A busca no centro é o command center. A faixa é a activity bar do Dark+, com as vistas da extensão. O fork do workbench não entra: a maquete esconde o corpo e deixa o título porque é uma janela desenhada na página, e isso seria outro produto. Cores, zoom, painéis e comandos continuam em `editor_shell.py` e em `editor-extension/`. `editor.html` continua a lei dos painéis. Onde o controle da janela do sistema contradiz a maquete, vale a janela do Code-OSS.

## 2026-12-10 — código do workbench

A casca igual ao desenho precisa do código do workbench. O clone raso de `microsoft/vscode`, commit `689f4929`, está em `Remote-Agent/code-oss`, fora do git deste repositório. Nesse código o nome do programa é `workspace-agent`. A barra de título tem 38 pixels, com o nome e a pasta à esquerda e o texto «Pesquisar arquivos por nome» no centro. O menu clássico começa oculto. A faixa continua a activity bar de 48 pixels e `#333333`, com o ícone inativo a 50%. A barra de status continua `#007ACC` com 22 pixels. O código fica guardado no ramo `workspace-agent` de `Matheus-Azevedo/vscode`. Compilado com Node 24.22.3 e `pnpm` 12.26.0, ele é o que o comando `code-oss` sobe, com `--no-sandbox`. A faixa de ícones e as duas metades do desenho ainda não estão nesse código. O conteúdo do chat e dos painéis continua nas changes seguintes.
