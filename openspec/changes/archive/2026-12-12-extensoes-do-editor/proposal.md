## Why

A busca de extensões do editor consulta o Open VSX. O marketplace é de cada produto. As extensões da comunidade que a pessoa já usa no Cursor e no VS Code entram de novo por esse registro, ou pelo pacote que já está na máquina. Esta change vem depois de `janela-do-editor`. O texto veio da change `ide` e da issue 14, sem corte. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`.

## What Changes

- A busca da metade Extensões consulta o Open VSX. A metade mostra Instaladas e Recomendadas.
- O marketplace da Microsoft fica de fora. A base é Code-OSS e o termo daquela galeria reserva o catálogo aos produtos oficiais.
- O VS Code guarda as extensões em `~/.vscode/extensions`. O Cursor guarda as suas em `~/.cursor/extensions`. Esta IDE não lista essas pastas sozinha.
- O `.vsix` que já está numa dessas pastas instala uma cópia aqui, em `editor/extensions`, dentro do diretório de dados do Code-OSS desta cópia. A IDE não chama a galeria da Microsoft para obter o arquivo e não escreve em `~/.cursor/extensions` nem em `~/.vscode/extensions`.
- Extensão que usa API só do Cursor ou só do VS Code da Microsoft não roda.
- Plugin de MCP, regra e skill continua na aba MCP e plugins, em `configuracoes-do-editor`. A origem «marketplace» dessa aba é o catálogo de plugins, separado desta galeria.

## Capabilities

### New Capabilities

- `extensoes-do-editor`: a galeria Open VSX do editor, como em `docs/design/editor.html`.

### Modified Capabilities

## Impact

- Depende da metade Extensões aberta em `janela-do-editor`.
- Não se implementa código até que seja pedido.
