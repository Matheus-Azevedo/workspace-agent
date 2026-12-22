## MODIFIED Requirements

### Requirement: Conta da extensão do Claude

Adicionar conta, em Contas e em Novo espaço, SHALL oferecer o método «Extensão do Claude» ao lado do Cursor. A conta de extensão SHALL pedir o nome e, enquanto não houver conta padrão, a escolha entre «Conta padrão da máquina» (`~/.claude`) e «Nova conta» (pasta própria). SHALL ser gravada em `accounts.json` com `provider` `claude-extension` e `configDir` (`default` ou `contas-claude/<id>`), sem `key`, `email` nem `adminKey`, sem chamada à Anthropic. A máquina SHALL aceitar várias contas de extensão e no máximo uma conta padrão. A pasta de uma conta não padrão SHALL ser criada vazia, `0700`, em `contas-claude/<id>/` na raiz de dados compartilhada, fora de `espacos/<id>/`. O formulário SHALL NOT pedir chave, e-mail, senha nem login.

#### Scenario: Conta de extensão no Novo espaço

- **WHEN** a pessoa, em Novo espaço, adiciona a conta «Plano» com o método Extensão do Claude e a opção Nova conta
- **THEN** `accounts.json` tem a conta «Plano» com `provider` `claude-extension`, `configDir` `contas-claude/<id>` e sem `key`
- **THEN** nenhum pedido sai para a Anthropic

#### Scenario: Pasta da conta sob a raiz de dados

- **WHEN** a conta «Plano» é criada com pasta própria
- **THEN** existe a pasta vazia `contas-claude/<id>/`, com modo `0700`, ao lado de `accounts.json`
- **THEN** nada é criado em `espacos/`

#### Scenario: Conta padrão

- **WHEN** a pessoa adiciona a conta «Pessoal» com a opção Conta padrão da máquina
- **THEN** a conta tem `configDir` `default`
- **THEN** nenhuma pasta é criada e nada sob `~/.claude` é alterado

#### Scenario: Só uma conta padrão

- **WHEN** já há uma conta padrão e a pessoa adiciona outra conta de extensão
- **THEN** o formulário não oferece Conta padrão da máquina e a nova conta tem pasta própria

#### Scenario: Dois métodos de conta

- **WHEN** a pessoa abre Adicionar conta
- **THEN** os métodos são Extensão do Claude e Cursor

### Requirement: Espaço com extensão

Criar espaço com uma conta de extensão SHALL gravar `provider` `claude-extension` e a conta em `espaco.json`, e esses valores SHALL NOT mudar. O espaço com conta de extensão SHALL contar como espaço com conta, embora a conta não tenha chave. Vários espaços SHALL poder usar a mesma conta de extensão. Escolher conta, num espaço `claude-extension` sem conta, SHALL listar só as contas de extensão.

#### Scenario: Espaço nasce com a extensão

- **WHEN** a pessoa cria o espaço Plano com a conta de extensão «Plano»
- **THEN** `espacos/plano/espaco.json` tem `provider` `claude-extension` e a conta «Plano»
- **THEN** o Início mostra o espaço com conta e com Abrir

#### Scenario: Duas contas de extensão em espaços diferentes

- **WHEN** o espaço Neoron usa a conta «Empresa» e o espaço Pessoal usa a conta padrão, e os dois estão abertos
- **THEN** a janela de Neoron abre com `CLAUDE_CONFIG_DIR` na pasta de «Empresa»
- **THEN** a janela de Pessoal abre sem `CLAUDE_CONFIG_DIR`

#### Scenario: Mesma conta em dois espaços

- **WHEN** os espaços Neoron e Inova usam a conta «Empresa»
- **THEN** as duas janelas abrem com `CLAUDE_CONFIG_DIR` na mesma pasta `contas-claude/<id>/`

#### Scenario: Escolher conta do mesmo método

- **WHEN** a conta de extensão do espaço Plano foi apagada, e existem uma conta de extensão «Empresa», uma conta `claude` legada e uma conta Cursor
- **THEN** Escolher conta do espaço Plano lista só «Empresa»
