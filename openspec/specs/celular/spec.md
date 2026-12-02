# celular

## Purpose

Mostrar o endereço da casa e o segredo gerado neste processo, e recusar pedido da casa sem esse segredo.

## Requirements

### Requirement: Domínio não vê o segredo

O domínio SHALL continuar sem socket e sem o segredo do celular. Quem gera, guarda e confere esse segredo SHALL ser o caso de uso.

#### Scenario: Gerar não passa pelo domínio

- **WHEN** o caso de uso gera o segredo do celular
- **THEN** o domínio não recebe esse valor e nenhum socket foi aberto pelo domínio

### Requirement: Segredo gerado aqui

Na primeira subida sem arquivo, o processo SHALL gerar o segredo e gravá-lo fora do repositório, legível só pelo usuário. A página SHALL mostrá-lo num campo só de leitura e SHALL NOT oferecer campo para a pessoa digitar outro. O corpo SHALL dizer que esse segredo não é a chave da plataforma.

#### Scenario: Primeira leitura

- **WHEN** não há arquivo de segredo e o cliente pede `GET /celular` em `127.0.0.1`
- **THEN** a resposta é 200 e o corpo mostra um segredo só de leitura
- **THEN** o corpo não tem campo editável de segredo
- **THEN** o corpo diz que ele não é a chave da plataforma
- **THEN** o arquivo fora do repositório fica com permissão só do usuário

### Requirement: Endereço da casa

A página SHALL mostrar o host e a porta em que a escuta da casa aceita conexão. Sem essa escuta, a página SHALL dizer que o endereço da casa não está disponível e SHALL continuar mostrando o segredo.

#### Scenario: Escuta no ar

- **WHEN** a escuta da casa aceita conexão e o cliente pede `GET /celular` em `127.0.0.1`
- **THEN** o corpo mostra o host e a porta dessa escuta

#### Scenario: Sem endereço

- **WHEN** a escuta da casa não aceita conexão e o cliente pede `GET /celular` em `127.0.0.1`
- **THEN** o corpo diz que o endereço da casa não está disponível
- **THEN** o corpo ainda mostra o segredo

### Requirement: Copiar e confirmar

A página SHALL oferecer copiar o segredo e gerar outro. Gerar outro SHALL pedir confirmação. Cancelar SHALL manter o segredo atual.

#### Scenario: Pedido de confirmação

- **WHEN** a pessoa pede para gerar outro e ainda não confirma
- **THEN** a página pergunta se gera outro segredo
- **THEN** o segredo atual continua valendo

#### Scenario: Cancelar

- **WHEN** a pessoa cancela a geração
- **THEN** o segredo mostrado é o mesmo de antes

### Requirement: Gerar outro invalida o anterior

Confirmar a geração SHALL substituir o segredo na hora. O valor anterior SHALL deixar de ser aceito. As pastas e a chave SHALL continuar iguais. A página SHALL marcar o botão de gerar como ocupado no envio.

#### Scenario: Novo segredo

- **WHEN** a pessoa confirma gerar outro
- **THEN** a página mostra um segredo diferente
- **THEN** o valor anterior passa a ser recusado na escuta da casa
- **THEN** o arquivo de pastas e o arquivo da chave continuam iguais

#### Scenario: Botão ocupado

- **WHEN** o cliente pede `GET /celular`
- **THEN** o documento marca o botão de gerar como ocupado e desabilitado no envio

### Requirement: Pedido sem segredo é recusado

A escuta da casa SHALL recusar pedido sem o segredo atual e pedido com outro valor. A resposta SHALL ser 401 e SHALL NOT conter o segredo, a chave da plataforma nem a lista de pastas. O pedido com o segredo atual SHALL ser aceito com 204 e corpo vazio. O log dessa escuta SHALL trazer método, caminho e status e SHALL NOT trazer o segredo.

#### Scenario: Sem credencial

- **WHEN** um cliente pede qualquer caminho na escuta da casa sem o segredo
- **THEN** a resposta é 401 e o corpo diz que o pedido foi recusado
- **THEN** o corpo não contém o segredo

#### Scenario: Credencial errada

- **WHEN** um cliente envia outro valor no lugar do segredo
- **THEN** a resposta é 401 e o corpo não contém o valor enviado nem o segredo atual

#### Scenario: Credencial certa

- **WHEN** um cliente envia o segredo atual
- **THEN** a resposta é 204 e o corpo é vazio

#### Scenario: Log sem segredo

- **WHEN** a escuta da casa responde um pedido
- **THEN** a linha registra método, caminho e status
- **THEN** a linha não contém o segredo
