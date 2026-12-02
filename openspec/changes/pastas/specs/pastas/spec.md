## ADDED Requirements

### Requirement: Lista vazia

A página SHALL informar que não há pasta quando a lista não tem item.

#### Scenario: Nenhuma pasta

- **WHEN** a lista não tem item e o cliente pede `GET /`
- **THEN** o corpo contém `Nenhuma pasta ainda.`

### Requirement: Cadastrar diretório existente

O processo SHALL gravar nome e caminho absoluto quando o nome ainda não está na lista e o caminho é um diretório que existe nesta máquina.

#### Scenario: Cadastro aceite

- **WHEN** a pessoa cadastra um nome novo com um diretório que existe
- **THEN** a lista passa a ter esse nome e esse caminho

### Requirement: Nome repetido não muda a lista

Nome já usado SHALL ser recusado e a lista SHALL permanecer igual.

#### Scenario: Nome já usado

- **WHEN** a pessoa cadastra um nome que já está na lista
- **THEN** a lista permanece igual
- **THEN** a página diz que nada foi gravado

### Requirement: Nome vazio não muda a lista

Nome vazio SHALL ser recusado e a lista SHALL permanecer igual.

#### Scenario: Nome vazio

- **WHEN** a pessoa cadastra com o nome vazio
- **THEN** a lista permanece igual
- **THEN** a página diz que nada foi gravado

### Requirement: Caminho inválido não muda a lista

Caminho relativo, ausente ou que não é diretório SHALL ser recusado e a lista SHALL permanecer igual.

#### Scenario: Caminho que não é pasta

- **WHEN** a pessoa cadastra um caminho que não existe ou não é diretório
- **THEN** a lista permanece igual
- **THEN** a página diz que nada foi gravado

#### Scenario: Caminho relativo

- **WHEN** a pessoa cadastra um caminho que não é absoluto
- **THEN** a lista permanece igual

### Requirement: Escolher pasta no computador

A escolha SHALL vir de um seletor de diretório desta máquina. O caminho mostrado SHALL ser o devolvido pelo seletor.

#### Scenario: Seletor devolve um diretório

- **WHEN** a pessoa pede para escolher e o seletor devolve um caminho
- **THEN** a página mostra esse caminho
- **THEN** a página sugere o nome do diretório

#### Scenario: Seletor cancelado ou ausente

- **WHEN** a pessoa pede para escolher e o seletor não devolve caminho
- **THEN** a lista permanece igual
- **THEN** a página não abre o cadastro

### Requirement: Retirar não apaga o diretório

Retirar SHALL tirar o nome da lista e SHALL NOT apagar o diretório no disco.

#### Scenario: Retirada confirmada

- **WHEN** a pessoa confirma a retirada de um nome da lista
- **THEN** a lista deixa de ter esse nome
- **THEN** o diretório continua no disco

### Requirement: Lista sobrevive ao arranque

A lista gravada SHALL voltar quando o processo sobe de novo com o mesmo arquivo.

#### Scenario: Novo arranque

- **WHEN** o processo sobe de novo com o mesmo arquivo de lista
- **THEN** a lista lida é a que foi gravada

### Requirement: Domínio não consulta o disco

O domínio SHALL recusar nome repetido sem abrir socket, sem ler segredo e sem consultar o disco.

#### Scenario: Recusa no domínio

- **WHEN** o domínio recebe um nome que já está na lista
- **THEN** a lista do domínio não muda
- **THEN** nenhum socket foi aberto pelo domínio
