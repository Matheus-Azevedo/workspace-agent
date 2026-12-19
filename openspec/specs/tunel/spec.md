# tunel

## Purpose

Ligar e desligar o caminho de fora, mostrar o endereço e avisar quando a ligação cair.

## Requirements

### Requirement: Domínio não vê o túnel

O domínio SHALL continuar sem socket, sem o endereço de fora e sem o segredo do celular. Quem liga e desliga o túnel SHALL ser o caso de uso.

#### Scenario: Ligar não passa pelo domínio

- **WHEN** o caso de uso liga o túnel
- **THEN** o domínio não recebe o endereço de fora e nenhum socket foi aberto pelo domínio

### Requirement: Túnel começa desligado

A seção Túnel SHALL começar sem endereço de fora. O corpo SHALL dizer que, em casa, o endereço da página Celular continua. A página Configurações SHALL mostrar o segredo na seção Celular. A seção Túnel SHALL NOT repetir esse segredo nem oferecer campo de chave da plataforma.

#### Scenario: Primeira leitura

- **WHEN** o cliente pede `GET /tunel` em `127.0.0.1` antes de ligar
- **THEN** a resposta é 200 e o corpo oferece ligar o túnel
- **THEN** o corpo não tem endereço `https`
- **THEN** o corpo diz que o endereço da página Celular continua
- **THEN** o segredo aparece na seção Celular e a seção Túnel não tem campo de chave

### Requirement: Ligar publica o endereço da casa

Ligar, na seção Celular do Início, SHALL abrir a ligação de saída do guia para `127.0.0.1` na porta da escuta da casa do guia. A seção SHALL mostrar a URL `https` devolvida, num campo só de leitura, e SHALL dizer que o segredo é o da mesma seção. A seção SHALL oferecer copiar esse endereço.

#### Scenario: Endereço publicado

- **WHEN** a escuta da casa do guia está no ar e a pessoa liga o túnel
- **THEN** o abridor recebe `http://127.0.0.1` e a porta dessa escuta
- **THEN** a seção mostra a URL `https` devolvida, só de leitura
- **THEN** a seção oferece copiar o endereço

### Requirement: Falha não deixa endereço

Sem a escuta da casa, sem o binário, ou se a ligação não devolver URL, a página SHALL dizer que o endereço de fora deixou de valer e SHALL NOT mostrar URL. O botão de ligar SHALL continuar.

#### Scenario: Ligação recusada

- **WHEN** a pessoa liga o túnel e o abridor não devolve URL
- **THEN** o corpo diz que o endereço de fora deixou de valer
- **THEN** o corpo não tem URL `https`
- **THEN** o corpo oferece ligar o túnel

#### Scenario: Sem escuta da casa

- **WHEN** a escuta da casa não está no ar e a pessoa liga o túnel
- **THEN** o abridor não é chamado
- **THEN** o corpo diz que o endereço de fora deixou de valer

### Requirement: Queda invalida o endereço

Se a ligação cair com o processo no ar, a página SHALL dizer que o caminho de fora caiu e que o endereço de fora deixou de valer. A URL anterior SHALL sumir. A escuta da casa SHALL continuar aceitando o segredo atual.

#### Scenario: Ligação caiu

- **WHEN** o túnel está ligado e a ligação cai
- **THEN** o corpo diz que o caminho de fora caiu
- **THEN** o corpo diz que o endereço de fora deixou de valer
- **THEN** o corpo não mostra a URL anterior
- **THEN** a escuta da casa ainda aceita o segredo atual

### Requirement: Desligar fecha só o caminho de fora

Desligar SHALL pedir confirmação. Cancelar SHALL manter a URL. Confirmar SHALL fechar a ligação e apagar a URL. A escuta da casa SHALL continuar aceitando o segredo atual. A página SHALL marcar o botão de desligar como ocupado no envio da confirmação.

#### Scenario: Pedido de confirmação

- **WHEN** a pessoa pede para desligar e ainda não confirma
- **THEN** a página pergunta se desliga o túnel
- **THEN** a URL atual continua visível

#### Scenario: Cancelar

- **WHEN** a pessoa cancela o desligamento
- **THEN** a URL mostrada é a mesma de antes

#### Scenario: Túnel desligado

- **WHEN** a pessoa confirma desligar
- **THEN** a ligação de saída é fechada
- **THEN** o corpo não mostra a URL
- **THEN** a escuta da casa ainda aceita o segredo atual

### Requirement: Log sem credencial do túnel

Ligar o túnel SHALL NOT acrescentar ao log da casa a URL pública nem qualquer token. O log SHALL continuar só com método, caminho e status.

#### Scenario: Log intacto

- **WHEN** a pessoa liga o túnel e a página mostra a URL
- **THEN** o log da escuta da casa não contém essa URL

### Requirement: Verificar o cloudflared

A página Túnel, desligada ou caída, SHALL oferecer verificar o `cloudflared`. Se o binário estiver no `PATH` ou for um executável em `~/.local/bin/cloudflared`, a página SHALL dizer que está instalado. A seção Túnel SHALL NOT repetir o segredo do celular nem oferecer campo de chave da plataforma. O domínio SHALL NOT receber o caminho do binário e SHALL NOT abrir socket nessa conferência.

#### Scenario: Binário presente

- **WHEN** a pessoa verifica e o binário está no `PATH`
- **THEN** a resposta é 200 e o corpo diz que o cloudflared está instalado
- **THEN** a seção Túnel não repete o segredo do celular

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

### Requirement: Um túnel por máquina

SHALL haver no máximo um túnel, segurado pelo guia. A janela de um espaço SHALL NOT ligar nem desligar o túnel. Fechar a janela de um espaço SHALL NOT desligar o túnel. Encerrar o guia SHALL desligar o túnel. Pelo túnel, o celular SHALL alcançar todos os espaços, com o mesmo segredo.

#### Scenario: Fechar um espaço com o túnel ligado

- **WHEN** o túnel está ligado e a pessoa fecha a janela de um espaço
- **THEN** a URL continua valendo

#### Scenario: Dois espaços pelo túnel

- **WHEN** o túnel está ligado e há dois espaços
- **THEN** `GET /pastas` pelo túnel traz os dois
