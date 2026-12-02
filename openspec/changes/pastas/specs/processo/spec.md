## MODIFIED Requirements

### Requirement: Página identifica o processo

A página em `127.0.0.1` SHALL identificar o processo como `workspace-agent`, SHALL oferecer listar, escolher, cadastrar e retirar pasta, e SHALL mostrar as abas Pastas, Chave, Celular e Túnel. SHALL NOT ter campo de chave da plataforma nem de segredo.

#### Scenario: Leitura da raiz

- **WHEN** um cliente pede `GET /` no endereço de loopback
- **THEN** a resposta é 200 e o corpo contém `workspace-agent`
- **THEN** o corpo oferece pasta
- **THEN** o corpo não tem campo de chave da plataforma nem de segredo
