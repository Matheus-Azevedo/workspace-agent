## MODIFIED Requirements

### Requirement: Espaço com extensão

Num espaço com a extensão do Claude e com «Claude pelo celular» desligado, `GET /runs/{agentId}/pergunta` SHALL responder 204 e `POST /runs/{agentId}/pergunta` SHALL responder 409 com a frase de só leitura.

#### Scenario: Espaço com extensão

- **WHEN** o celular pede a pergunta e depois envia uma resposta para uma conversa `ext-`
- **THEN** as respostas são 204 e 409
