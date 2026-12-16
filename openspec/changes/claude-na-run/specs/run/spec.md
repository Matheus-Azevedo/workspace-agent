## ADDED Requirements

### Requirement: Adaptador pelo espaço

O runtime de um espaço SHALL montar um adaptador só, pelo provedor gravado em `espaco.json`: o do Cursor para `cursor` e o do Claude para `claude`. `Runs` SHALL falar só com esse adaptador. Uma conversa restaurada cujo id não é do adaptador do espaço SHALL responder que o agente salvo não foi encontrado e SHALL NOT chamar o adaptador. O domínio SHALL NOT importar nenhum dos dois SDKs.

#### Scenario: Espaço Claude

- **WHEN** o runtime do espaço Claude Pesquisa sobe e a pessoa envia um prompt
- **THEN** o adaptador Claude abre a run
- **THEN** o adaptador do Cursor não existe nesse runtime

#### Scenario: Conversa de outro provedor

- **WHEN** `conversations.json` de um espaço Claude tem uma conversa `agent-…` e a pessoa envia texto nela
- **THEN** a resposta é 404 e diz que o agente salvo não foi encontrado
- **THEN** o adaptador Claude não é chamado

### Requirement: Várias runs no espaço Claude

As regras de entrega da spec `run` SHALL valer para o espaço Claude: com uma run em `running`, `steer` SHALL mandar o texto à mesma sessão, `queue` SHALL guardar o texto até a run terminar e `parallel` SHALL abrir outra sessão Claude com 201, sem parar a anterior. Cada agente SHALL usar o próprio cliente. Sem chave na conta do espaço, a run SHALL NOT começar.

#### Scenario: Paralelo no Claude

- **WHEN** uma run Claude está em `running` e a pessoa envia noutra conversa do mesmo espaço
- **THEN** a resposta é 201 com outro agente `claude-…`
- **THEN** a primeira run continua em `running`

#### Scenario: Espaço sem conta

- **WHEN** o espaço Claude ficou sem conta e chega um `POST /runs` para ele
- **THEN** a resposta é 409 e diz que uma run local não começa
- **THEN** o adaptador Claude não é chamado

### Requirement: Celular na mesma API

O celular SHALL listar, continuar e parar as conversas Claude pelas mesmas rotas, encaminhadas pelo guia ao espaço. O runtime de um espaço Claude SHALL guardar a lista Claude em `modelos.json`, e `GET /modelos` SHALL trazer esses modelos na lista unida, com a forma da resposta de hoje: os modelos Claude com `parameters` vazio e `choice.id` igual a `auto` para Padrão. Um chat novo aberto pelo celular SHALL usar a escolha do celular só quando o espaço tem esse modelo; senão, a escolha do espaço. A resposta SHALL NOT trazer a chave nem o provedor de autenticação.

#### Scenario: Lista do celular

- **WHEN** o celular autenticado pede a lista de conversas e há uma conversa Claude num espaço
- **THEN** ela aparece com id do agente, o nome do espaço como pasta e o estado
- **THEN** a resposta não contém a chave

#### Scenario: Modelos no celular

- **WHEN** há um espaço Claude e um espaço Cursor com listas guardadas e o celular autenticado pede `GET /modelos`
- **THEN** a resposta é 200 com os modelos Claude, de `parameters` vazio, e os do Cursor
- **THEN** não é 409

#### Scenario: Modelo Claude num espaço Cursor

- **WHEN** o celular escolhe um modelo Claude e abre um chat novo num espaço Cursor
- **THEN** a run abre no Cursor com a escolha do espaço
- **THEN** a resposta é 201

### Requirement: Best-of-n pelo provedor

`/best-of-n` SHALL criar um checkout a cada modelo da lista do provedor do espaço.

#### Scenario: Best-of-n no espaço Claude

- **WHEN** o espaço é Claude e a pessoa envia `/best-of-n`
- **THEN** cada checkout leva o id de um modelo Claude
- **THEN** nenhum checkout leva um modelo do Cursor
