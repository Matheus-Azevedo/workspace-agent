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

Na primeira subida do guia sem arquivo, o guia SHALL gerar o segredo e gravá-lo fora do repositório, legível só pelo usuário. O segredo SHALL ser um só para todos os espaços. A seção Celular do Início SHALL mostrá-lo num campo só de leitura e SHALL NOT oferecer campo para a pessoa digitar outro. A seção SHALL dizer que esse segredo não é a chave da plataforma. A janela de um espaço SHALL NOT mostrar o segredo.

#### Scenario: Primeira leitura

- **WHEN** não há arquivo de segredo e a pessoa abre a seção Celular do Início
- **THEN** a seção mostra um segredo só de leitura
- **THEN** não há campo editável de segredo
- **THEN** a seção diz que ele não é a chave da plataforma
- **THEN** o arquivo fora do repositório fica com permissão só do usuário

### Requirement: Endereço da casa

A seção Celular do Início SHALL mostrar o host e a porta em que a escuta da casa do guia aceita conexão. Sem essa escuta, a seção SHALL dizer que o endereço da casa não está disponível, SHALL dizer o motivo quando a porta estiver ocupada e SHALL continuar mostrando o segredo.

#### Scenario: Escuta no ar

- **WHEN** a escuta da casa do guia aceita conexão e a pessoa abre a seção Celular
- **THEN** a seção mostra o host e a porta dessa escuta

#### Scenario: Sem endereço

- **WHEN** a escuta da casa não aceita conexão
- **THEN** a seção diz que o endereço da casa não está disponível
- **THEN** a seção ainda mostra o segredo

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

Confirmar a geração SHALL substituir o segredo na hora, para todos os espaços. O valor anterior SHALL deixar de ser aceito. Os espaços, as contas e as chaves SHALL continuar iguais. A seção SHALL marcar o botão de gerar como ocupado no envio.

#### Scenario: Novo segredo

- **WHEN** a pessoa confirma gerar outro
- **THEN** a seção mostra um segredo diferente
- **THEN** o valor anterior passa a ser recusado na escuta da casa
- **THEN** `espacos/` e `accounts.json` continuam iguais

### Requirement: Pedido sem segredo é recusado

A escuta da casa do guia SHALL recusar pedido sem o segredo atual e pedido com outro valor. A resposta SHALL ser 401 e SHALL NOT conter o segredo, a chave da plataforma nem a lista de espaços. O pedido com o segredo atual numa rota desconhecida SHALL ser aceito com 204 e corpo vazio. O log dessa escuta SHALL trazer método, caminho e status e SHALL NOT trazer o segredo nem a credencial interna.

#### Scenario: Sem credencial

- **WHEN** um cliente pede qualquer caminho na escuta da casa sem o segredo
- **THEN** a resposta é 401 e o corpo diz que o pedido foi recusado
- **THEN** nenhum runtime de espaço recebe o pedido

#### Scenario: Credencial certa

- **WHEN** um cliente envia o segredo atual numa rota desconhecida
- **THEN** a resposta é 204 e o corpo é vazio

#### Scenario: Log sem segredo

- **WHEN** a escuta da casa responde um pedido encaminhado
- **THEN** a linha registra método, caminho e status
- **THEN** a linha não contém o segredo nem a credencial interna
