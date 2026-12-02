# modelo

## Purpose

Oferecer os modelos da conta confirmada e usar a escolha na run local.

## Requirements

### Requirement: Modelo da conta

Quando a chave já foi confirmada, a seção Chave SHALL mostrar, abaixo dos dados da conta, a lista de modelos dessa conta e os pontos de cada modelo. A primeira opção SHALL ser Auto. Sem conta confirmada, a seção SHALL NOT oferecer essa lista. O botão Atualizar SHALL pedir a lista de novo. A escolha SHALL ser a usada na run local. A chave SHALL NOT entrar nessa lista nem no arquivo da escolha.

#### Scenario: Sem conta

- **WHEN** não há chave gravada e o cliente pede `GET /`
- **THEN** a página não oferece modelo nem Atualizar

#### Scenario: Lista abaixo da conta

- **WHEN** a conta já respondeu e a lista devolve um modelo com um ponto
- **THEN** o nome da conta aparece antes do seletor de modelo
- **THEN** a página mostra o modelo, o ponto e o botão Atualizar
- **THEN** a chave não aparece

#### Scenario: Atualizar

- **WHEN** a pessoa clica em Atualizar
- **THEN** a lista é pedida de novo
- **THEN** a página diz que a lista foi atualizada

#### Scenario: Escolha na run

- **WHEN** a pessoa escolhe um modelo e um ponto e o celular abre uma run
- **THEN** a run usa esse modelo e esse ponto
- **THEN** o arquivo da escolha não contém a chave
