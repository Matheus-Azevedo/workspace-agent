## ADDED Requirements

### Requirement: Fio na janela

`GET /` SHALL ser a conversa deste processo. A página SHALL listar um item por agente e, no item aberto, o pedido, a resposta e a ferramenta, na ordem em que aconteceram. A página SHALL NOT trazer a chave nem o segredo.

#### Scenario: Conversa com um pedido

- **WHEN** uma run foi aberta numa pasta cadastrada e o cliente pede `GET /`
- **THEN** a resposta é 200
- **THEN** o corpo mostra o pedido e a resposta dessa conversa
- **THEN** o corpo não contém a chave

### Requirement: Enviar, conduzir e parar

A página SHALL oferecer um campo de prompt. Enviar numa conversa aberta, com a run parada, SHALL entregar o texto ao mesmo agente. Enviar com a run em curso SHALL conduzir essa run, sem abrir outro agente. Enviar com uma pasta cadastrada e sem conversa aberta SHALL abrir outra conversa. Parar SHALL cancelar a run que está em curso. O texto do prompt SHALL NOT entrar na aba Logs.

#### Scenario: Outro prompt na mesma conversa

- **WHEN** a conversa está aberta, a run anterior terminou e a pessoa envia outro prompt
- **THEN** o agente é o mesmo e o fio passa a mostrar os dois pedidos

#### Scenario: Conduzir a run em curso

- **WHEN** a run está em curso e a pessoa envia outra instrução pela página
- **THEN** o agente continua o mesmo
- **THEN** a run em curso recebe essa instrução

#### Scenario: Parar

- **WHEN** a run está em curso e a pessoa para pela página
- **THEN** a run deixa de estar em curso

### Requirement: Modelo no compositor

O compositor SHALL mostrar a escolha de modelo gravada para a run local. Auto SHALL ser o padrão quando não há escolha. Mudar a escolha na página SHALL gravar no mesmo lugar que o app lê, e a próxima conversa nova SHALL usar essa escolha.

#### Scenario: Escolha já gravada

- **WHEN** há um modelo gravado e o cliente pede `GET /`
- **THEN** o compositor mostra esse modelo

#### Scenario: Troca na página

- **WHEN** a pessoa escolhe outro modelo da conta no compositor
- **THEN** a escolha gravada passa a ser esse modelo
- **THEN** o arquivo da escolha não contém a chave

### Requirement: Comandos no compositor

Com uma pasta na conversa, o compositor SHALL listar os comandos dessa pasta e os de `~/.cursor/commands/`, com nome e descrição, sem o corpo. Enviar um prompt que é exatamente esse nome SHALL entregar o corpo à run e SHALL mostrar na conversa o nome que a pessoa enviou.

#### Scenario: Lista sem o corpo

- **WHEN** a pasta da conversa tem um comando e o cliente pede `GET /`
- **THEN** o compositor mostra o nome e a descrição
- **THEN** o corpo do comando não está na página

#### Scenario: Envio do nome

- **WHEN** a pessoa envia exatamente o nome de um comando listado
- **THEN** a run recebe o corpo
- **THEN** a conversa mostra o nome
