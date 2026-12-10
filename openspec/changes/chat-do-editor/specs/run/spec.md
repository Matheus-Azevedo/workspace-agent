## MODIFIED Requirements

### Requirement: Run ocupada

Um envio na conversa cuja run está em `running` SHALL chamar `steer` dessa run e SHALL NOT responder 409. A resposta atual SHALL ceder. Outro agente SHALL NOT ser aberto. Se a conta recusar o `steer`, a resposta SHALL dizer que a mensagem não entrou e SHALL NOT abrir outro agente. Um `POST /runs` que abre outro agente enquanto já existe run em `running` SHALL responder 409, SHALL dizer que já existe uma run e SHALL NOT chamar o envio. Cada conta SHALL ter o seu cliente. O cliente da primeira pasta SHALL NOT atender outra conta.

#### Scenario: Direcionar

- **WHEN** a run ainda está em `running` e a mesma conversa envia outro texto
- **THEN** o texto entra nessa run
- **THEN** a resposta não é 409

#### Scenario: Steer recusado

- **WHEN** a run ainda está em `running`, a mesma conversa envia outro texto e a conta recusa o steer
- **THEN** a resposta diz que a mensagem não entrou
- **THEN** outro agente não é aberto

#### Scenario: Segunda run recusada

- **WHEN** a run ainda está em `running` e chega um pedido de abrir outro agente
- **THEN** a resposta é 409 e diz que já existe uma run
