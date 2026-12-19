# modelo

## Purpose

Oferecer os modelos da conta confirmada e usar a escolha na run local.

## Requirements

### Requirement: Modelo da conta

Com o segredo, `GET /modelos` SHALL devolver uma lista só, com os modelos de todos os espaços, sem repetir id, os pontos e a escolha do celular. Cada runtime SHALL guardar em `espacos/<id>/modelos.json` a lista que leu da conta, sem a chave, e o guia SHALL montar a resposta desses arquivos, sem subir runtime. Sem nenhuma lista guardada, o guia SHALL pedir a lista ao primeiro espaço com conta, subindo-o sem janela se preciso. A primeira escolha SHALL ser Auto. Sem nenhum espaço com chave, `GET /modelos` SHALL responder 409. `POST /modelos` SHALL gravar a escolha do celular no guia e SHALL NOT mudar o `model.json` de nenhum espaço. Um id fora da lista SHALL ser recusado como hoje. A forma das respostas SHALL ser a de hoje. A chave SHALL NOT entrar nessa lista nem nos arquivos.

#### Scenario: Sem conta

- **WHEN** nenhum espaço tem conta com chave e o celular pede `GET /modelos` com o segredo
- **THEN** a resposta é 409

#### Scenario: Lista para o celular

- **WHEN** Neoron e Inova têm listas guardadas, as duas com `auto` e `composer` e só a de Inova com `gpt-x`
- **THEN** `GET /modelos` traz `auto`, `composer` e `gpt-x`, cada um uma vez, e a escolha do celular
- **THEN** nenhum runtime foi subido
- **THEN** a chave não aparece

#### Scenario: Escolha do celular separada do editor

- **WHEN** o celular grava `gpt-x` e o editor de Inova está com `composer`
- **THEN** o `model.json` de Inova continua com `composer`
- **THEN** `GET /modelos` traz `gpt-x` como escolha

### Requirement: Modelo do chat aberto pelo celular

Um chat novo aberto pelo celular (`POST /runs`) SHALL usar o modelo e os pontos escolhidos no celular quando esse modelo existe na lista do espaço. Quando não existe, a run SHALL usar a escolha do espaço, em `model.json`. Continuar um chat existente pelo celular (`POST /runs/{agentId}`) SHALL usar o modelo gravado nessa conversa e SHALL NOT usar a escolha do celular. Conversa sem modelo gravado SHALL usar a escolha do espaço. Isso SHALL valer para qualquer espaço, de qualquer conta.

#### Scenario: Escolha na run

- **WHEN** o celular grava `gpt-x` com um ponto e abre um chat novo em Inova, que tem `gpt-x`
- **THEN** a run usa `gpt-x` e esse ponto
- **THEN** a conversa grava `gpt-x` como o seu modelo

#### Scenario: Modelo que o espaço não tem

- **WHEN** o celular grava `gpt-x` e abre um chat novo em Neoron, que não tem `gpt-x`, com `composer` no `model.json`
- **THEN** a run usa `composer`
- **THEN** a resposta continua 201

#### Scenario: Chat existente mantém o modelo

- **WHEN** a conversa de Neoron nasceu com `composer`, o celular grava `gpt-x` e continua essa conversa
- **THEN** a run continua com `composer`
