## MODIFIED Requirements

### Requirement: Continuação no mesmo agente

`POST /runs/{agentId}` SHALL enviar o prompt ao mesmo agente e SHALL devolver uma run nova quando a anterior já não está em `running`. Se este processo subiu de novo e o `agentId` está na relação local, SHALL retomar esse agente na pasta cadastrada antes de enviar. Se o SDK não encontrar o agente, SHALL responder 404 e SHALL retirar o item da relação. O domínio SHALL NOT chamar o SDK.

#### Scenario: Outro prompt

- **WHEN** a run anterior terminou e o celular envia outro prompt nesse agente
- **THEN** a resposta é 201, o id do agente é o mesmo e o id da run é outro

#### Scenario: Depois de encerrar o processo

- **WHEN** a conversa foi aberta, o processo encerrou, subiu de novo e o celular envia outro prompt nesse `agentId` com o segredo
- **THEN** a resposta é 201 e o id do agente é o mesmo
- **THEN** o envio usa a pasta cadastrada dessa conversa

#### Scenario: Agente que o SDK não acha

- **WHEN** o celular envia outro prompt num `agentId` da relação e o SDK não retoma esse agente
- **THEN** a resposta é 404
- **THEN** esse `agentId` deixa de aparecer em `GET /conversas`
