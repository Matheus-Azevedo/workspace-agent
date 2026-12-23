## MODIFIED Requirements

### Requirement: MCP, plugins e skills não se aplicam

No espaço com extensão, as abas MCP e plugins e Skills SHALL listar o que a conta do Claude e os diretórios do espaço têm, e SHALL NOT mostrar os servidores, plugins e skills do workspace. O espaço SHALL NOT criar `mcp.json`, `plugins/` nem `skills.json`, e `GET /comandos` SHALL responder a lista vazia na forma de hoje.

#### Scenario: Aba MCP com aviso

- **WHEN** a pessoa abre a aba MCP e plugins num espaço com extensão
- **THEN** vê o aviso de onde a lista vem e os servidores da conta e dos diretórios, com nome, alcance, tipo e alvo, e nenhum segredo

#### Scenario: Comandos vazios

- **WHEN** o celular pede `GET /comandos` do espaço com extensão
- **THEN** a resposta é `200` com a lista vazia

## ADDED Requirements

### Requirement: Gerenciar MCP e plugins da conta

O app SHALL adicionar, editar e remover servidores MCP e instalar, ativar, desativar, atualizar e desinstalar plugins só pelos comandos `claude mcp` e `claude plugin`, na pasta da conta do espaço. Segredo SHALL NOT ir na linha de comando nem na resposta.

#### Scenario: Token por stdin

- **WHEN** a pessoa adiciona um servidor com variável secreta
- **THEN** o valor vai por stdin e não aparece nos argumentos nem no documento

#### Scenario: Editar que falha

- **WHEN** a pessoa edita um servidor e o comando de adicionar falha
- **THEN** o servidor anterior volta a existir

### Requirement: Skills da conta e dos repositórios

O app SHALL criar, editar e excluir skills em `skills/` da conta e em `.claude/skills/` dos diretórios do espaço, e SHALL NOT alterar skill sincronizada, de plugin ou atrás de link simbólico.

#### Scenario: Nome com caminho

- **WHEN** chega uma skill com nome `../x`
- **THEN** nada é gravado

### Requirement: Logins desta máquina

A aba Repositórios SHALL mostrar o host e o usuário de cada login de `gh` e `glab`, separados das conexões do app, com Entrar e Sair. SHALL NOT mostrar token.

#### Scenario: Sair

- **WHEN** a pessoa confirma Sair num login
- **THEN** o app roda o `auth logout` daquele host
