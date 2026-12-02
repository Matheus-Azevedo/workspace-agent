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

A página Túnel SHALL começar sem endereço de fora. O corpo SHALL dizer que, em casa, o endereço da página Celular continua. SHALL NOT mostrar o segredo do celular nem campo de chave da plataforma.

#### Scenario: Primeira leitura

- **WHEN** o cliente pede `GET /tunel` em `127.0.0.1` antes de ligar
- **THEN** a resposta é 200 e o corpo oferece ligar o túnel
- **THEN** o corpo não tem endereço `https`
- **THEN** o corpo diz que o endereço da página Celular continua
- **THEN** o corpo não mostra o segredo do celular nem campo de chave da plataforma

### Requirement: Ligar publica o endereço da casa

Ligar SHALL abrir a ligação de saída para `127.0.0.1` na porta da escuta da casa. A página SHALL mostrar a URL `https` devolvida, num campo só de leitura, e SHALL dizer que o segredo é o da página Celular. A página SHALL oferecer copiar esse endereço.

#### Scenario: Endereço publicado

- **WHEN** a escuta da casa está no ar e a pessoa liga o túnel
- **THEN** o abridor recebe `http://127.0.0.1` e a porta dessa escuta
- **THEN** o corpo mostra a URL `https` devolvida, só de leitura
- **THEN** o corpo diz que o segredo é o da página Celular
- **THEN** o corpo oferece copiar o endereço

#### Scenario: Botão ocupado

- **WHEN** o cliente pede `GET /tunel`
- **THEN** o documento marca o botão de ligar como ocupado e desabilitado no envio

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
