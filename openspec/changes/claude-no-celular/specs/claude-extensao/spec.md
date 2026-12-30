## MODIFIED Requirements

### Requirement: Envio recusado como somente leitura

No espaço com extensão e com «Claude pelo celular» desligado, `POST /runs` com esse espaço, `POST /runs/<agente>` e `POST /runs/<agente>/<run>/cancel` SHALL responder `409` em texto, «Este espaço é somente leitura no celular. Continue a conversa na extensão do Claude, no computador.», sem abrir run, sem escrever em disco e sem chamar SDK. As rotas e os corpos dos outros espaços SHALL continuar iguais.

#### Scenario: Chat novo recusado

- **WHEN** o celular pede `POST /runs` com o espaço Plano
- **THEN** a resposta é `409` com a frase de somente leitura

#### Scenario: Continuar recusado

- **WHEN** o celular pede `POST /runs/ext-<id>` com um prompt
- **THEN** a resposta é `409` com a frase de somente leitura
- **THEN** o prompt não vai para Logs

#### Scenario: Parar recusado

- **WHEN** o celular pede `POST /runs/ext-<id>/<id>/cancel`
- **THEN** a resposta é `409` com a frase de somente leitura

#### Scenario: Sem modelo do espaço com extensão

- **WHEN** o celular pede `GET /modelos` com um espaço Cursor e um espaço com extensão
- **THEN** a lista unida tem só os modelos do espaço Cursor
