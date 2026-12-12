# extensoes-do-editor

## Purpose

A metade Extensões consulta o Open VSX. A cópia instalada fica em `editor/extensions`, dentro do diretório desta cópia. O desenho permanece o de `docs/design/editor.html`.

## Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` à risca. Ordem, cópia, cores e o que cada clique abre SHALL ser os desse arquivo. Dado fictício do desenho SHALL NOT virar nome fixo de produto.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML
- **THEN** a tela construída fica igual ao HTML

### Requirement: Galeria de extensões

A busca de extensões SHALL consultar o Open VSX. A metade SHALL mostrar Instaladas e Recomendadas. O marketplace da Microsoft SHALL NOT ser a galeria. As extensões já instaladas no Cursor e no VS Code SHALL NOT aparecer sozinhas. Um pacote `.vsix` já presente em `~/.cursor/extensions` ou em `~/.vscode/extensions` SHALL poder ser instalado nesta IDE. A cópia instalada SHALL ficar em `editor/extensions`, dentro do diretório de dados do usuário desta cópia definido em `janela-do-editor`, e SHALL NOT ser escrita em `~/.cursor/extensions` nem em `~/.vscode/extensions`. Extensão que usa API só do Cursor ou só do VS Code da Microsoft SHALL NOT rodar. Plugin de MCP, regra e skill SHALL continuar na aba MCP e plugins, separado desta galeria.

#### Scenario: Busca

- **WHEN** a pessoa busca uma extensão
- **THEN** a busca consulta o Open VSX
- **THEN** a galeria da Microsoft não é consultada

#### Scenario: Extensão da comunidade

- **WHEN** a mesma extensão da API pública existe no Cursor, no VS Code e no Open VSX
- **THEN** esta IDE instala a cópia dela a partir do Open VSX
- **WHEN** o pacote só está na pasta do Cursor ou do VS Code nesta máquina
- **THEN** a pessoa instala esse `.vsix` nesta IDE
- **THEN** a cópia fica em `editor/extensions` e as pastas do Cursor e do VS Code continuam como estavam

#### Scenario: O que não entra na galeria

- **WHEN** a pessoa abre MCP e plugins
- **THEN** esse catálogo continua o de plugin, separado da extensão de editor
