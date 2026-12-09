## ADDED Requirements

### Requirement: Lista de conversas retomáveis

O celular autenticado SHALL ler em `GET /conversas` as conversas locais que este processo abriu e que ainda têm pasta cadastrada. Cada item SHALL trazer o `agentId` e o nome da pasta. O corpo SHALL NOT trazer o texto do pedido, a chave nem o segredo. Pedido sem o segredo SHALL ser recusado.

#### Scenario: Lista depois de subir de novo

- **WHEN** uma conversa foi aberta numa pasta cadastrada, o processo encerrou, subiu de novo e o celular pede `GET /conversas` com o segredo
- **THEN** a resposta é 200 e o corpo contém esse `agentId` e o nome da pasta
- **THEN** o corpo não contém o texto do pedido nem a chave

#### Scenario: Sem segredo

- **WHEN** o cliente pede `GET /conversas` sem o segredo
- **THEN** a resposta é 401

### Requirement: Arquivo sem o pedido

O processo SHALL gravar o `agentId` e o nome da pasta fora do repositório, legível só pelo usuário. O arquivo SHALL NOT conter o prompt, a chave nem o segredo. Pasta retirada da lista SHALL sair dessa relação.

#### Scenario: Gravação ao abrir

- **WHEN** o celular abre uma run numa pasta cadastrada
- **THEN** o arquivo passa a ter o `agentId` e o nome dessa pasta
- **THEN** o arquivo não contém o texto do pedido

#### Scenario: Pasta retirada

- **WHEN** a pessoa retira a pasta da lista
- **THEN** a conversa dessa pasta deixa de aparecer em `GET /conversas`
