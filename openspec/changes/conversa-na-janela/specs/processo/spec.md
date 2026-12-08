## MODIFIED Requirements

### Requirement: Página identifica o processo

A página em `127.0.0.1` SHALL identificar o processo como `workspace-agent` e SHALL mostrar as abas Conversas, Configurações e Logs. `GET /` SHALL ser a conversa e SHALL ter campo de prompt. Configurações SHALL estar em `/configuracoes`, com as seções Chave, Celular, Túnel e, por último, Pastas, e SHALL NOT ter campo de prompt.

#### Scenario: Leitura da raiz

- **WHEN** um cliente pede `GET /` no endereço de loopback
- **THEN** a resposta é 200 e o corpo contém `workspace-agent`
- **THEN** o corpo mostra as abas Conversas, Configurações e Logs
- **THEN** o corpo tem campo de prompt

#### Scenario: Configurações sem prompt

- **WHEN** um cliente pede `GET /configuracoes` no endereço de loopback
- **THEN** a resposta é 200
- **THEN** o corpo oferece pasta
- **THEN** o corpo não tem campo de prompt
