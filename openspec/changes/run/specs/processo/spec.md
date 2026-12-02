## MODIFIED Requirements

### Requirement: Página identifica o processo

A página em `127.0.0.1` SHALL identificar o processo como `workspace-agent`, SHALL oferecer listar, escolher, cadastrar e retirar pasta, e SHALL mostrar as abas Pastas, Chave, Celular e Túnel. SHALL NOT ter campo de chave da plataforma, de segredo nem de prompt.

#### Scenario: Leitura da raiz

- **WHEN** um cliente pede `GET /` no endereço de loopback
- **THEN** a resposta é 200 e o corpo contém `workspace-agent`
- **THEN** o corpo oferece pasta
- **THEN** o corpo não tem campo de chave da plataforma, de segredo nem de prompt

### Requirement: Encerrar para de escutar

Encerrar o processo SHALL fechar a escuta em `127.0.0.1`, a escuta da casa, o túnel de saída, se estiver ligado, e o cliente do SDK, se ele tiver subido.

#### Scenario: Processo encerrado

- **WHEN** o processo é encerrado com o túnel ligado e o cliente do SDK aberto
- **THEN** o endereço de loopback desta subida deixa de aceitar conexão
- **THEN** a escuta da casa desta subida deixa de aceitar conexão
- **THEN** a ligação de saída é fechada
- **THEN** o cliente do SDK é fechado
