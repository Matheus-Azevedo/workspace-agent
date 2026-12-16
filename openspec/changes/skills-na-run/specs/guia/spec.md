## MODIFIED Requirements

### Requirement: Encaminhar ao espaço

O guia SHALL encaminhar `POST /runs` e `GET /comandos?pasta=` ao runtime do espaço com o nome pedido. O guia SHALL encaminhar `GET /runs/{agentId}/{runId}`, `POST /runs/{agentId}`, `POST /runs/{agentId}/{runId}/cancel`, `GET /runs/{agentId}/pergunta` e `POST /runs/{agentId}/pergunta` ao runtime dono do agente. O status e o corpo do runtime SHALL voltar ao celular sem mudança. Nome que não é espaço SHALL ter 404 «Essa pasta não está na lista.». Agente que nenhum espaço tem SHALL ter 404, depois de o guia reler as conversas do disco.

#### Scenario: Run no espaço

- **WHEN** o celular envia `POST /runs` com `folder` `workspace-neoron`
- **THEN** o runtime de Neoron recebe o pedido
- **THEN** o celular recebe 201 com `agentId` e `runId`

#### Scenario: Continuação pelo agente

- **WHEN** o celular envia `POST /runs/{agentId}` de uma conversa de Inova
- **THEN** o runtime de Inova recebe o pedido

#### Scenario: Espaço desconhecido

- **WHEN** o celular envia `POST /runs` com um nome que não é espaço
- **THEN** a resposta é 404 e nenhum runtime é subido

#### Scenario: Pergunta pelo agente

- **WHEN** o celular envia `GET /runs/{agentId}/pergunta` ou `POST /runs/{agentId}/pergunta` de uma conversa de Inova
- **THEN** o runtime de Inova recebe o pedido com a credencial interna, sem o segredo do celular
- **THEN** o celular recebe o status e o corpo do runtime sem mudança

#### Scenario: Sem segredo

- **WHEN** o cliente envia `POST /runs/{agentId}/pergunta` sem o segredo
- **THEN** a resposta é 401 e nenhum runtime recebe o pedido
