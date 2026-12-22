## MODIFIED Requirements

### Requirement: Conta e chave

A aba de conta da janela de um espaço SHALL ser Detalhes da conta do espaço. Num espaço Cursor, ela SHALL ter inicial, nome, e-mail, plano, o consumo do período dessa conta, a renovação, o link Abrir a conta no Cursor e a chave dessa conta, com Trocar. Num espaço com extensão, ela SHALL ser como em `claude-extensao`. Trocar SHALL renovar a chave da mesma conta, como em `chave`. A aba SHALL NOT listar outras contas, SHALL NOT trocar de conta e SHALL NOT oferecer Adicionar, Sair nem Apagar conta, que ficam em Contas, no Início. O consumo SHALL ser o período da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O gasto de um agente SHALL NOT ocupar o lugar desse período. O editor SHALL NOT inventar esse número. Sem o sinal de limite desse período, a troca para o Composer SHALL NOT acontecer. Se a leitura falhar, a página SHALL dizer que não leu o consumo e o link SHALL permanecer. O link SHALL abrir `https://cursor.com/dashboard`, SHALL trazer o ícone de abrir fora e SHALL NOT ser um botão cheio. A chave SHALL NOT aparecer.

#### Scenario: Detalhes

- **WHEN** a pessoa abre a aba de conta na janela de um espaço Cursor
- **THEN** vê plano, o consumo de Auto e Composer, o consumo dos outros modelos, a renovação, o link Abrir a conta no Cursor e Trocar
- **THEN** não vê lista de contas, Adicionar, Sair nem Apagar
- **THEN** o valor da chave não está na tela

#### Scenario: Consumo ilegível

- **WHEN** a leitura do período da conta falha
- **THEN** a página diz que não leu o consumo
- **THEN** o link Abrir a conta no Cursor continua

### Requirement: Provedor da conta

Cada conta em `accounts.json` SHALL ter no campo `provider` o valor `cursor` ou `claude-extension`. Conta sem o campo SHALL ser lida como `cursor`. O valor `claude`, já gravado, SHALL ser lido como descontinuado (ver `espacos`) e SHALL NOT ser lido como `cursor`. O arquivo SHALL continuar `0600` e cada gravação SHALL segurar `accounts.lock`. A cópia da chave no topo do arquivo SHALL existir só para conta `cursor`. Só a chave de conta `cursor` SHALL ir a `api.cursor.com`.

#### Scenario: Arquivo de hoje

- **WHEN** `accounts.json` tem uma conta sem `provider`
- **THEN** essa conta é do Cursor
- **THEN** os espaços dela funcionam como antes

#### Scenario: Topo sem a chave legada

- **WHEN** o campo `active` de `accounts.json` aponta para uma conta `claude`
- **THEN** o topo de `accounts.json` não tem `key`

### Requirement: Trazer de outro espaço

A aba MCP e plugins SHALL ter «Trazer de outro espaço», com os outros espaços que têm servidores e plugins do workspace, inclusive o descontinuado. Escolher um espaço SHALL copiar para este espaço os servidores adicionados à mão e os plugins dele. O servidor copiado SHALL levar comando, argumentos, pasta, variáveis, endereço, transporte e cabeçalhos, exceto `Authorization`, e SHALL NOT levar `secret` nem `oauth`. O plugin instalado SHALL ter a pasta copiada para `plugins/` deste espaço e SHALL ser registrado no caminho novo. O plugin de Esta máquina SHALL ser registrado no mesmo caminho, sem cópia. O servidor e o plugin copiados SHALL chegar desligados. O servidor de endereço SHALL pedir Entrar. Nome que já existe neste espaço SHALL NOT ser copiado. A aba SHALL dizer quantos vieram e quantos já existiam. O espaço de origem SHALL NOT mudar, aberto ou fechado. Logs SHALL NOT trazer variável, cabeçalho nem token.

#### Scenario: Copiar sem token

- **WHEN** o espaço Cursor Loja tem o servidor `github` por endereço com login feito e a pessoa, no espaço Pesquisa, traz de Loja
- **THEN** Pesquisa tem `github` desligado, com o mesmo endereço, sem `oauth` e sem `secret`
- **THEN** o estado de `github` pede Entrar
- **THEN** Loja continua com `github` ligado e com login

#### Scenario: Origem descontinuada

- **WHEN** a pessoa traz de um espaço descontinuado que tem o servidor `lint`
- **THEN** este espaço passa a ter `lint` desligado
- **THEN** nenhum arquivo do espaço de origem muda

#### Scenario: Nome repetido

- **WHEN** este espaço já tem `postgres` e o espaço de origem também
- **THEN** o `postgres` deste espaço não muda
- **THEN** a aba diz que um já existia

#### Scenario: Plugin copiado

- **WHEN** o espaço de origem tem o plugin `docs`, instalado do catálogo, ligado
- **THEN** este espaço passa a ter `docs` desligado, numa cópia da pasta dentro de `plugins/` deste espaço
- **THEN** os servidores de `docs` aparecem neste espaço

#### Scenario: Origem apagada depois

- **WHEN** a pessoa trouxe `docs` de Loja e depois apaga o espaço Loja
- **THEN** `docs` continua funcionando neste espaço

### Requirement: Catálogo de plugins pelo provedor

A origem Marketplace SHALL ser o catálogo `cursor/plugins`, e o rótulo SHALL dizer de qual catálogo é. O workspace SHALL NOT consultar o catálogo da Anthropic.

#### Scenario: Catálogo do Cursor

- **WHEN** a pessoa busca no Marketplace
- **THEN** a lista vem de `cursor/plugins`
- **THEN** nenhum pedido sai para o catálogo da Anthropic

### Requirement: Skills pelo provedor

A aba Skills SHALL mostrar e a run SHALL receber os grupos Cursor, Plugin, Agente e Suas. SHALL NOT haver grupo lido de `~/.claude/skills`. O interruptor de cada skill SHALL continuar no `skills.json` do espaço, pelo nome.

#### Scenario: Espaço Cursor

- **WHEN** a pessoa abre Skills
- **THEN** vê os grupos Cursor, Plugin, Agente e Suas
- **THEN** não vê o grupo Claude nem o interruptor das regras do Cursor

## REMOVED Requirements

### Requirement: Conta Claude no Início

**Reason**: O provedor `claude` foi descontinuado (ADR-008).
**Migration**: Conta legada segue `espacos`, «Provedor claude descontinuado».

### Requirement: Detalhes da conta Claude

**Reason**: A janela do espaço `claude` não abre mais.
**Migration**: Sair e Apagar ficam em Contas.

### Requirement: Gasto das runs da conta

**Reason**: Só a run Claude somava gasto.
**Migration**: `claude-spend.json` fica no disco e deixa de ser lido.

### Requirement: Chave Admin da conta Claude

**Reason**: Sem Detalhes Claude e sem leitura de gasto.
**Migration**: A `adminKey` gravada sai com Sair ou Apagar da conta, e continua fora de Logs e do fio.

### Requirement: Gasto da organização

**Reason**: Sem chave Admin.
**Migration**: O gasto fica no Console da Anthropic.

### Requirement: MCP e plugins no espaço Claude

**Reason**: Sem espaço `claude` aberto; o nome `workspace` deixa de ser reservado.
**Migration**: «MCP e plugins» e «Trazer de outro espaço».

### Requirement: Interruptor das regras do Cursor

**Reason**: Só valia na run Claude.
**Migration**: `cursorRules` em `skills.json` é ignorado.
