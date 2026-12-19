# processo

## Purpose

Subir e encerrar o processo nesta máquina e abrir a página em `127.0.0.1` numa janela `--app`.

## Requirements

### Requirement: Janela escuta em loopback

A escuta local do runtime de um espaço SHALL ficar só em `127.0.0.1`. A porta SHALL ser a que o sistema entregar nesta subida e SHALL ser gravada em `espacos/<id>/runtime.json`, modo `0600`, com a credencial interna. A escuta SHALL recusar com 401 pedido sem essa credencial, salvo `/mcp/retorno`.

#### Scenario: Endereço da janela

- **WHEN** o runtime de um espaço sobe
- **THEN** o endereço da escuta local é `127.0.0.1`
- **THEN** `runtime.json` do espaço traz a porta e fica com modo `0600`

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
