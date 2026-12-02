# processo

## Purpose

Subir e encerrar o processo nesta máquina e abrir a página em `127.0.0.1` numa janela `--app`.

## Requirements

### Requirement: Janela escuta em loopback

A janela SHALL escutar apenas em `127.0.0.1`. A porta dessa escuta SHALL ser a que o sistema entregar nesta subida.

#### Scenario: Endereço da janela

- **WHEN** o processo sobe
- **THEN** o endereço da janela é `127.0.0.1`

### Requirement: Domínio não abre socket

O domínio SHALL registrar o processo como no ar ou parado sem abrir socket, sem ler segredo e sem chamar o SDK.

#### Scenario: Subida no domínio

- **WHEN** o caso de uso marca o processo como no ar
- **THEN** o estado fica no ar e nenhum socket foi aberto pelo domínio

### Requirement: Página identifica o processo

A página em `127.0.0.1` SHALL identificar o processo como `workspace-agent` e SHALL mostrar só as abas Configurações e Logs. `GET /` SHALL ser Configurações, com as seções Chave, Celular, Túnel e, por último, Pastas. SHALL NOT ter campo de prompt.

#### Scenario: Leitura da raiz

- **WHEN** um cliente pede `GET /` no endereço de loopback
- **THEN** a resposta é 200 e o corpo contém `workspace-agent`
- **THEN** o corpo oferece pasta
- **THEN** o corpo mostra as abas Configurações e Logs
- **THEN** o corpo não tem campo de prompt

### Requirement: Janela sem barra de endereço

Ao subir, o processo SHALL abrir essa página numa janela `--app` do Chrome ou do Edge.

#### Scenario: Motor presente

- **WHEN** o processo sobe e o Chrome ou o Edge está disponível
- **THEN** o lançador recebe `--app` e o endereço `127.0.0.1` desta subida

#### Scenario: Motor ausente

- **WHEN** o processo sobe e nem o Chrome nem o Edge estão disponíveis
- **THEN** o processo continua escutando em `127.0.0.1` e a janela permanece fechada

### Requirement: Encerrar para de escutar

Encerrar o processo SHALL fechar a escuta em `127.0.0.1`, a escuta da casa, o túnel de saída, se estiver ligado, e o cliente do SDK, se ele tiver subido.

#### Scenario: Processo encerrado

- **WHEN** o processo é encerrado com o túnel ligado e o cliente do SDK aberto
- **THEN** o endereço de loopback desta subida deixa de aceitar conexão
- **THEN** a escuta da casa desta subida deixa de aceitar conexão
- **THEN** a ligação de saída é fechada
- **THEN** o cliente do SDK é fechado
