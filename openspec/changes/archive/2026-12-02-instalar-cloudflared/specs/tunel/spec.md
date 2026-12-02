## ADDED Requirements

### Requirement: Verificar o cloudflared

A página Túnel, desligada ou caída, SHALL oferecer verificar o `cloudflared`. Se o binário estiver no `PATH` ou for um executável em `~/.local/bin/cloudflared`, a página SHALL dizer que está instalado. O corpo SHALL NOT mostrar o segredo do celular nem a chave da plataforma. O domínio SHALL NOT receber o caminho do binário e SHALL NOT abrir socket nessa conferência.

#### Scenario: Binário presente

- **WHEN** a pessoa verifica e o binário está no `PATH`
- **THEN** a resposta é 200 e o corpo diz que o cloudflared está instalado
- **THEN** o corpo não mostra o segredo do celular

#### Scenario: Binário ausente

- **WHEN** a pessoa verifica e o binário não está no `PATH` nem em `~/.local/bin`
- **THEN** a página pergunta se instala o cloudflared
- **THEN** nenhum download começa

#### Scenario: Conferência fora do domínio

- **WHEN** o caso de uso verifica o binário
- **THEN** o domínio não recebe o caminho e nenhum socket foi aberto pelo domínio

### Requirement: Instalar só com confirmação

Confirmar SHALL gravar o binário oficial do Linux em `~/.local/bin/cloudflared`, executável, sem rodá-lo. `x86_64` SHALL pedir `cloudflared-linux-amd64` e `aarch64` SHALL pedir `cloudflared-linux-arm64`, em `https://github.com/cloudflare/cloudflared/releases/latest/download/`. Cancelar SHALL NOT baixar. Outra arquitetura, rede ausente ou corpo vazio SHALL NOT deixar binário no destino e a página SHALL dizer que não foi possível instalar.

#### Scenario: Confirmação grava o binário

- **WHEN** a pessoa confirma a instalação em `x86_64` e o download responde 200 com conteúdo
- **THEN** `~/.local/bin/cloudflared` fica executável com esse conteúdo
- **THEN** o binário não é executado
- **THEN** a página diz que o cloudflared está instalado

#### Scenario: Cancelar não baixa

- **WHEN** a página pergunta e a pessoa cancela
- **THEN** o download não começa e o destino não muda

#### Scenario: Falha não deixa binário

- **WHEN** a pessoa confirma e o download falha
- **THEN** o destino não existe e a página diz que não foi possível instalar

#### Scenario: Arquitetura sem pacote

- **WHEN** a pessoa confirma numa arquitetura que não é `x86_64` nem `aarch64`
- **THEN** o download não começa e a página diz que não foi possível instalar
