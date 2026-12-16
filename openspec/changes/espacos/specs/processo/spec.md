## MODIFIED Requirements

### Requirement: Janela escuta em loopback

A escuta local do runtime de um espaço SHALL ficar só em `127.0.0.1`. A porta SHALL ser a que o sistema entregar nesta subida e SHALL ser gravada em `espacos/<id>/runtime.json`, modo `0600`, com a credencial interna. A escuta SHALL recusar com 401 pedido sem essa credencial, salvo `/mcp/retorno`.

#### Scenario: Endereço da janela

- **WHEN** o runtime de um espaço sobe
- **THEN** o endereço da escuta local é `127.0.0.1`
- **THEN** `runtime.json` do espaço traz a porta e fica com modo `0600`

### Requirement: Encerrar para de escutar

Encerrar o runtime de um espaço SHALL fechar a escuta local dele, a ponte do SDK dele e apagar o `runtime.json` dele, e SHALL soltar o lock do espaço. Encerrar o runtime de um espaço SHALL NOT fechar a escuta da casa nem o túnel. Encerrar o guia SHALL fechar a escuta da casa e o túnel, se estiver ligado.

#### Scenario: Runtime encerrado

- **WHEN** o runtime de um espaço encerra com o cliente do SDK aberto
- **THEN** a escuta local dele deixa de aceitar conexão
- **THEN** o cliente do SDK é fechado
- **THEN** a escuta da casa continua aceitando o segredo

#### Scenario: Guia encerrado

- **WHEN** o guia encerra com o túnel ligado
- **THEN** a escuta da casa deixa de aceitar conexão
- **THEN** a ligação de saída é fechada
