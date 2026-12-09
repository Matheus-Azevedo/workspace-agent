## MODIFIED Requirements

### Requirement: Run ocupada

Um envio na conversa cuja run está em `running` SHALL entrar nessa run e SHALL NOT responder 409. A resposta atual SHALL ceder. Outro agente SHALL NOT ser aberto. Um `POST /runs` que abre outro agente enquanto já existe run em `running` SHALL responder 409, SHALL dizer que já existe uma run e SHALL NOT chamar o envio.

#### Scenario: Direcionar

- **WHEN** a run ainda está em `running` e a mesma conversa envia outro texto
- **THEN** o texto entra nessa run
- **THEN** a resposta não é 409

#### Scenario: Segunda run recusada

- **WHEN** a run ainda está em `running` e chega um pedido de abrir outro agente
- **THEN** a resposta é 409 e diz que já existe uma run
