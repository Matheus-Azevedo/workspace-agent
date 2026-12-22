## ADDED Requirements

### Requirement: Espaço descontinuado fora do celular

O guia SHALL deixar o espaço com `provider` `claude` fora de `GET /pastas`, `GET /conversas` e `GET /modelos`, e SHALL NOT subir o runtime dele. `POST /runs` com o nome desse espaço e as rotas de um agente dele SHALL responder `409` em texto, dizendo que o provedor foi descontinuado. Os outros espaços SHALL continuar iguais.

#### Scenario: Listas sem o legado

- **WHEN** há um espaço Cursor e um espaço descontinuado com `conversations.json` e `modelos.json`, e o celular pede pastas, conversas e modelos
- **THEN** as três respostas trazem só o que é do espaço Cursor

#### Scenario: Run recusada

- **WHEN** o celular pede `POST /runs` com o nome do espaço descontinuado
- **THEN** a resposta é `409` e nenhum runtime sobe
