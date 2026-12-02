## MODIFIED Requirements

### Requirement: Página identifica o processo

A página em `127.0.0.1` SHALL identificar o processo como `workspace-agent` e SHALL mostrar só as abas Configurações e Logs. `GET /` SHALL ser Configurações, com as seções Chave, Celular, Túnel e, por último, Pastas. SHALL NOT ter campo de prompt.

#### Scenario: Leitura da raiz

- **WHEN** um cliente pede `GET /` no endereço de loopback
- **THEN** a resposta é 200 e o corpo contém `workspace-agent`
- **THEN** o corpo oferece pasta
- **THEN** o corpo mostra as abas Configurações e Logs
- **THEN** o corpo não tem campo de prompt
