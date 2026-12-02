## MODIFIED Requirements

### Requirement: Encerrar para de escutar

Encerrar o processo SHALL fechar a escuta em `127.0.0.1`, a escuta da casa e o túnel de saída, se estiver ligado.

#### Scenario: Processo encerrado

- **WHEN** o processo é encerrado com o túnel ligado
- **THEN** o endereço de loopback desta subida deixa de aceitar conexão
- **THEN** a escuta da casa desta subida deixa de aceitar conexão
- **THEN** a ligação de saída é fechada
