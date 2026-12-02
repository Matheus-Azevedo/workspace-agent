# run

## Purpose

O celular lista as pastas, cria o agente local, acompanha, continua e cancela.

## Requirements

### Requirement: Domínio não chama o SDK

O domínio SHALL registrar agente, run, estado e linhas sem importar o SDK, sem abrir socket e sem ler chave ou segredo. Quem chama o porto SHALL ser o caso de uso.

#### Scenario: Registro sem SDK

- **WHEN** o caso de uso registra uma run pelo porto
- **THEN** o domínio não importa o SDK e nenhum socket foi aberto pelo domínio

### Requirement: Celular lê a lista

A escuta da casa SHALL devolver nome e caminho das pastas cadastradas a quem apresentar o segredo. O corpo SHALL NOT conter o segredo nem a chave da plataforma.

#### Scenario: Lista autenticada

- **WHEN** o celular pede `GET /pastas` com o segredo
- **THEN** a resposta é 200 e o corpo traz o nome e o caminho cadastrados
- **THEN** o corpo não contém o segredo

### Requirement: Sem chave a run não começa

Sem chave gravada, `POST /runs` com o segredo SHALL responder 409, SHALL dizer que uma run local não começa e SHALL NOT chamar o porto.

#### Scenario: Pedido sem chave

- **WHEN** não há chave gravada e o celular envia `POST /runs` com o segredo, uma pasta da lista e um prompt
- **THEN** a resposta é 409 e diz que uma run local não começa
- **THEN** o porto não é chamado

### Requirement: Pasta da lista

`POST /runs` SHALL recusar nome que não está na lista e caminho que deixou de ser diretório, sem chamar o porto e sem alterar a lista.

#### Scenario: Nome ausente

- **WHEN** o celular pede uma run com um nome que não está na lista
- **THEN** a resposta é 404 e diz que essa pasta não está na lista
- **THEN** a lista permanece igual e o porto não é chamado

#### Scenario: Diretório ausente

- **WHEN** o nome está na lista e o caminho não é um diretório
- **THEN** a resposta é 404 e diz que essa pasta não existe
- **THEN** o porto não é chamado

### Requirement: Agente local na pasta

Com chave gravada e pasta válida, `POST /runs` SHALL abrir o agente no caminho dessa pasta, com o prompt, e SHALL responder 201 com o id do agente, o id da run e o estado `running`. A resposta SHALL NOT conter a chave, o segredo nem o token da bridge. O porto SHALL receber runtime local e o modelo `auto`, e SHALL NOT receber runtime de nuvem.

#### Scenario: Run criada

- **WHEN** há chave gravada e o celular envia a pasta cadastrada e um prompt
- **THEN** a resposta é 201 e traz o id do agente, o id da run e o estado `running`
- **THEN** o porto recebe o caminho dessa pasta, o prompt e o modelo `auto`, sem runtime de nuvem
- **THEN** a resposta não contém a chave nem o segredo

### Requirement: Prompt vazio

Prompt vazio SHALL ser recusado sem chamar o porto.

#### Scenario: Prompt em branco

- **WHEN** o celular envia `POST /runs` com o prompt vazio
- **THEN** a resposta é 400 e diz para informar o prompt
- **THEN** o porto não é chamado

### Requirement: Acompanhar em linhas

`GET /runs/{agentId}/{runId}` SHALL escrever uma linha JSON por evento: texto do assistente, ferramenta com nome e estado, e o estado da run por último. O log SHALL registrar método, caminho e status, e SHALL NOT incluir prompt, chave, segredo nem token da bridge.

#### Scenario: Linhas da run

- **WHEN** o celular pede a run criada e o porto emite texto, uma ferramenta e o estado `finished`
- **THEN** o corpo tem uma linha com o texto, uma linha com o nome e o estado da ferramenta, e a última linha é o estado `finished`
- **THEN** o log é método, caminho e status, sem o prompt e sem o segredo

### Requirement: Continuação no mesmo agente

`POST /runs/{agentId}` SHALL enviar o prompt ao mesmo agente e SHALL devolver uma run nova quando a anterior já não está em `running`.

#### Scenario: Outro prompt

- **WHEN** a run anterior terminou e o celular envia outro prompt nesse agente
- **THEN** a resposta é 201, o id do agente é o mesmo e o id da run é outro

### Requirement: Run ocupada

Se o agente já tem run em `running`, um novo prompt SHALL responder 409, SHALL dizer que já existe uma run e SHALL NOT chamar o envio.

#### Scenario: Segunda run recusada

- **WHEN** a run ainda está em `running` e o celular envia outro prompt
- **THEN** a resposta é 409 e diz que já existe uma run
- **THEN** o envio não é chamado

### Requirement: Cancelar termina a run

Cancelar a run em `running` SHALL pedir o cancelamento ao porto, SHALL responder 200 com estado `cancelled` e SHALL NOT retomar essa run. Outro prompt no mesmo agente SHALL criar outra run.

#### Scenario: Run cancelada

- **WHEN** o celular cancela a run em `running`
- **THEN** a resposta é 200 e o estado é `cancelled`
- **THEN** uma leitura seguinte dessa run traz o estado `cancelled` e não abre outra run

#### Scenario: Continuação depois do cancelamento

- **WHEN** a run foi cancelada e o celular envia outro prompt no mesmo agente
- **THEN** a resposta é 201 e o id da run é outro

### Requirement: Run que já terminou não cancela

Cancelar uma run que não está em `running` SHALL responder 409 e SHALL dizer que essa run já não pode ser cancelada.

#### Scenario: Cancelamento tardio

- **WHEN** o celular cancela uma run já em `finished`
- **THEN** a resposta é 409 e diz que essa run já não pode ser cancelada

### Requirement: Pedido sem segredo

Pedido da run sem o segredo SHALL ser recusado e SHALL NOT chamar o porto.

#### Scenario: Sem segredo

- **WHEN** o celular envia `POST /runs` sem o segredo
- **THEN** a resposta é 401
- **THEN** o porto não é chamado
