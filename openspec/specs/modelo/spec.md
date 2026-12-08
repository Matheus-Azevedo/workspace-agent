# modelo

## Purpose

Oferecer os modelos da conta confirmada e usar a escolha na run local.

## Requirements

### Requirement: Modelo da conta

A janela SHALL NOT oferecer a lista de modelos. Com o segredo e a chave gravada, `GET /modelos` SHALL devolver os modelos da conta, os pontos e a escolha atual. A primeira escolha SHALL ser Auto. Sem chave, `GET /modelos` SHALL responder 409. `POST /modelos` SHALL gravar a escolha usada na run local. A chave SHALL NOT entrar nessa lista nem no arquivo da escolha.

#### Scenario: Sem conta

- **WHEN** não há chave gravada e o celular pede `GET /modelos` com o segredo
- **THEN** a resposta é 409

#### Scenario: Lista para o celular

- **WHEN** a conta já respondeu e a lista devolve um modelo com um ponto
- **THEN** `GET /modelos` traz o modelo, o ponto e a escolha Auto
- **THEN** a janela não mostra o seletor de modelo
- **THEN** a chave não aparece

#### Scenario: Escolha na run

- **WHEN** o celular grava um modelo e um ponto e abre uma run
- **THEN** a run usa esse modelo e esse ponto
- **THEN** o arquivo da escolha não contém a chave
