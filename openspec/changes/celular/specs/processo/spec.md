## ADDED Requirements

### Requirement: Janela escuta em loopback

A janela SHALL escutar apenas em `127.0.0.1`. A porta dessa escuta SHALL ser a que o sistema entregar nesta subida.

#### Scenario: Endereço da janela

- **WHEN** o processo sobe
- **THEN** o endereço da janela é `127.0.0.1`

## MODIFIED Requirements

### Requirement: Encerrar para de escutar

Encerrar o processo SHALL fechar a escuta em `127.0.0.1` e a escuta da casa.

#### Scenario: Processo encerrado

- **WHEN** o processo é encerrado
- **THEN** o endereço de loopback desta subida deixa de aceitar conexão
- **THEN** a escuta da casa desta subida deixa de aceitar conexão

## REMOVED Requirements

### Requirement: Processo escuta só em loopback

**Reason**: O ADR-002 manda este processo escutar a rede da casa. A janela continua em `127.0.0.1`.
**Migration**: A janela passa a cumprir «Janela escuta em loopback». A escuta da casa fica na spec `celular`.
