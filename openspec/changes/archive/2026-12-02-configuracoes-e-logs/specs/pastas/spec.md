## MODIFIED Requirements

### Requirement: Página usa a tela do desenho

A página em `127.0.0.1` SHALL usar a tela Configurações do desenho, com barra, as abas Configurações e Logs, as seções Chave, Celular, Túnel, Área de trabalho e Pastas, frase, lista e botão de escolher, e SHALL linkar a folha `/base.css`. A lista de pastas SHALL ser o último bloco da página. A seção Área de trabalho SHALL vir antes da lista.

#### Scenario: Leitura da raiz com a tela

- **WHEN** a lista está vazia e o cliente pede `GET /`
- **THEN** o corpo contém `class="screen"`, `class="topbar"` e `workspace-agent`
- **THEN** o corpo linka `/base.css`
- **THEN** o corpo contém `Nenhuma pasta ainda.` e `Escolher pasta`
- **THEN** o corpo contém as abas Configurações e Logs
- **THEN** a lista de pastas vem depois das seções Chave, Celular, Túnel e Área de trabalho
