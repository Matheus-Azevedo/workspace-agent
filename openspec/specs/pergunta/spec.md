# pergunta

## Purpose

Levar ao celular a pergunta com alternativas que segura a run e devolver a resposta à mesma run.

## Requirements

### Requirement: Pergunta pendente pelo celular

`GET /runs/{agentId}/pergunta` na escuta do espaço SHALL devolver 200 com a pergunta pendente desse agente: `id`, `title` e `questions`, cada item com `prompt`, `options` e `multiple`, com o mesmo texto e as mesmas opções que o cartão do chat do editor mostra. Sem pergunta pendente, SHALL devolver 204 com corpo vazio. Agente que o espaço não tem SHALL ter 404 «Essa run não existe.». A resposta SHALL NOT trazer a chave, o segredo do celular nem a credencial interna. A tela que mostra as opções SHALL ficar no app.

#### Scenario: Pergunta pendente

- **WHEN** a run do agente pergunta «Qual banco?» com as opções Postgres e SQLite e o celular pede `GET /runs/{agentId}/pergunta`
- **THEN** a resposta é 200 com o `id` da pergunta, o prompt «Qual banco?», as opções Postgres e SQLite e `multiple` falso

#### Scenario: Sem pergunta

- **WHEN** a run do agente não está esperando pergunta
- **THEN** `GET /runs/{agentId}/pergunta` responde 204 com corpo vazio

#### Scenario: Agente desconhecido

- **WHEN** o celular pede a pergunta de um agente que o espaço não tem
- **THEN** a resposta é 404 «Essa run não existe.»

### Requirement: Resposta pelo celular

`POST /runs/{agentId}/pergunta` SHALL aceitar `{"id", "answers"}`, com uma resposta por pergunta na ordem, ou `{"id", "skip": true}`. Aceita, a resposta SHALL voltar à mesma run como se viesse do editor, e a run SHALL seguir. A resposta SHALL ser 200. `id` que não é mais o da pergunta pendente SHALL ter 409 «Essa pergunta já foi respondida.», e a run SHALL NOT receber essa resposta. Faltando resposta para alguma pergunta, SHALL ser 400, e a pergunta SHALL continuar pendente. O fio da conversa SHALL registrar a pergunta e a resposta como hoje, com a indicação de que a resposta veio do celular. A run SHALL continuar esperando sem prazo enquanto ninguém responde.

#### Scenario: A pessoa escolhe uma opção

- **WHEN** a pergunta pendente tem o `id` `pergunta-3` e o celular envia `{"id": "pergunta-3", "answers": ["SQLite"]}`
- **THEN** a resposta é 200
- **THEN** a run recebe SQLite e segue

#### Scenario: Pular

- **WHEN** o celular envia `{"id": "pergunta-3", "skip": true}`
- **THEN** a run recebe a pergunta como pulada, como no Pular do editor

#### Scenario: Resposta atrasada

- **WHEN** a `pergunta-3` já foi respondida e o celular envia uma resposta com `id` `pergunta-3`
- **THEN** a resposta é 409 «Essa pergunta já foi respondida.» e a run não recebe a resposta

#### Scenario: Resposta incompleta

- **WHEN** a pergunta pendente tem duas perguntas e o celular envia só uma resposta
- **THEN** a resposta é 400 e a pergunta continua pendente

### Requirement: Uma pergunta para os dois lados

A pergunta pendente SHALL ser a mesma para o editor e para o celular. A primeira resposta, de qualquer lado, SHALL valer; a outra SHALL NOT chegar à run. O editor SHALL fechar o cartão quando o celular responder.

#### Scenario: Editor primeiro

- **WHEN** a pessoa responde no cartão do editor e depois o celular envia a resposta da mesma pergunta
- **THEN** o celular recebe 409 e a run recebeu só a resposta do editor

#### Scenario: Celular primeiro

- **WHEN** o celular responde a pergunta
- **THEN** o cartão do editor fecha e o fio mostra a resposta vinda do celular

### Requirement: Espaço com extensão

Num espaço com a extensão do Claude e com «Claude pelo celular» desligado, `GET /runs/{agentId}/pergunta` SHALL responder 204 e `POST /runs/{agentId}/pergunta` SHALL responder 409 com a frase de só leitura.

#### Scenario: Espaço com extensão

- **WHEN** o celular pede a pergunta e depois envia uma resposta para uma conversa `ext-`
- **THEN** as respostas são 204 e 409

### Requirement: Log da pergunta

Logs SHALL registrar só «Pergunta respondida pelo celular.» ou «Pergunta pulada pelo celular.», sem o texto da pergunta, das opções ou da resposta, e sem chave, segredo ou credencial. A leitura da pergunta SHALL NOT entrar em Logs.

#### Scenario: Log sem o texto

- **WHEN** o celular responde «SQLite» à pergunta «Qual banco?»
- **THEN** o log tem «Pergunta respondida pelo celular.» e não contém «Qual banco?» nem «SQLite»
