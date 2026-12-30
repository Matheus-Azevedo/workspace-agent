# guia

## Purpose

Manter um processo-guia, sem janela, dono da escuta da casa, do segredo do celular e do túnel, compartilhado por todos os espaços.

## Requirements

### Requirement: Um guia por máquina

Um processo-guia, sem janela, SHALL ser o dono da escuta da casa, do segredo do celular e do túnel. SHALL haver no máximo um guia no ar, garantido por lock em `guia.lock`. Um segundo guia SHALL sair com código 0 sem abrir porta. Qualquer lançador e qualquer runtime de espaço que não ache o guia SHALL subi-lo. O guia SHALL gravar a porta de controle em `127.0.0.1` e o pid em `guia.json`.

#### Scenario: Dois lançadores ao mesmo tempo

- **WHEN** o lançador de Acme e o de Orion sobem juntos
- **THEN** há um guia no ar
- **THEN** a escuta da casa responde numa porta só

### Requirement: Porta ocupada não é silêncio

Se a porta 8765 estiver ocupada por outro programa, o guia SHALL continuar no ar para o Início, SHALL registrar no Logs que a porta está ocupada e o Início SHALL dizer «A porta 8765 está ocupada por outro programa.». O guia SHALL NOT encerrar outro programa que não seja um runtime antigo desta cópia.

#### Scenario: Porta tomada

- **WHEN** outro programa escuta a 8765 e o guia sobe
- **THEN** o Início mostra que a porta está ocupada
- **THEN** o outro programa continua no ar

### Requirement: Guia continua sem janela

O guia SHALL continuar no ar depois que a última janela de espaço e o Início fecham. O Início SHALL oferecer Encerrar o guia, que fecha a escuta da casa e o túnel. Subir com a sessão SHALL ser uma opção do Início, desligada no começo.

#### Scenario: Última janela fechada

- **WHEN** a pessoa fecha a última janela de espaço
- **THEN** o celular, com o segredo, ainda recebe a lista de pastas

#### Scenario: Encerrar o guia

- **WHEN** a pessoa aciona Encerrar o guia e confirma
- **THEN** a escuta da casa deixa de aceitar conexão
- **THEN** o túnel é desligado

### Requirement: Espaços como pastas

`GET /pastas` com o segredo SHALL devolver um item por espaço, na ordem de criação, com `name` igual ao nome do espaço e `path` igual à raiz principal. A resposta SHALL vir do disco, sem subir runtime. Um espaço criado SHALL aparecer na lista seguinte. A forma do corpo SHALL ser a de hoje.

#### Scenario: Dois espaços

- **WHEN** há os espaços Acme e Orion e o celular pede `GET /pastas` com o segredo
- **THEN** o corpo traz `{"folders": [{"name": "workspace-acme", "path": …}, {"name": "workspace-orion", "path": …}]}`
- **THEN** nenhum runtime foi subido

### Requirement: Conversas de todos os espaços

`GET /conversas` com o segredo SHALL juntar as conversas de todos os espaços, abertos e fechados, as das abas abertas e as do histórico. A lista SHALL vir agrupada por espaço, na ordem de `GET /pastas`, e, dentro de cada espaço, na ordem do histórico dele. Cada item SHALL trazer `agentId`, `runId`, `folder` igual ao nome do espaço e `status`. Espaço fechado SHALL ser lido do disco, sem subir runtime. Uma conversa aberta pelo celular SHALL nascer no espaço escolhido e SHALL aparecer no histórico desse espaço no editor. Cada conversa SHALL trazer, quando houver, `title`, `updatedAt` e `open`; `open` só é verdadeiro se a conversa está numa janela do computador naquele momento.

#### Scenario: Espaço fechado

- **WHEN** Orion está fechado com uma conversa gravada e Acme está aberto com outra
- **THEN** `GET /conversas` traz as duas
- **THEN** a de Orion tem `folder` `workspace-orion`

#### Scenario: Agrupadas por espaço

- **WHEN** Acme vem antes de Orion em `GET /pastas`, Acme tem duas conversas e Orion uma, gravadas em ordem alternada
- **THEN** `GET /conversas` traz as duas de Acme seguidas e depois a de Orion

#### Scenario: Chat novo pelo celular

- **WHEN** o celular abre um chat novo em Orion
- **THEN** a conversa aparece no histórico de Orion quando a janela de Orion abre

### Requirement: Encaminhar ao espaço

O guia SHALL encaminhar `POST /runs` e `GET /comandos?pasta=` ao runtime do espaço com o nome pedido. O guia SHALL encaminhar `GET /runs/{agentId}/{runId}`, `POST /runs/{agentId}`, `POST /runs/{agentId}/{runId}/cancel`, `GET /runs/{agentId}/pergunta` e `POST /runs/{agentId}/pergunta` ao runtime dono do agente. O status e o corpo do runtime SHALL voltar ao celular sem mudança. Nome que não é espaço SHALL ter 404 «Essa pasta não está na lista.». Agente que nenhum espaço tem SHALL ter 404, depois de o guia reler as conversas do disco.

#### Scenario: Run no espaço

- **WHEN** o celular envia `POST /runs` com `folder` `workspace-acme`
- **THEN** o runtime de Acme recebe o pedido
- **THEN** o celular recebe 201 com `agentId` e `runId`

#### Scenario: Continuação pelo agente

- **WHEN** o celular envia `POST /runs/{agentId}` de uma conversa de Orion
- **THEN** o runtime de Orion recebe o pedido

#### Scenario: Espaço desconhecido

- **WHEN** o celular envia `POST /runs` com um nome que não é espaço
- **THEN** a resposta é 404 e nenhum runtime é subido

#### Scenario: Pergunta pelo agente

- **WHEN** o celular envia `GET /runs/{agentId}/pergunta` ou `POST /runs/{agentId}/pergunta` de uma conversa de Orion
- **THEN** o runtime de Orion recebe o pedido com a credencial interna, sem o segredo do celular
- **THEN** o celular recebe o status e o corpo do runtime sem mudança

#### Scenario: Sem segredo

- **WHEN** o cliente envia `POST /runs/{agentId}/pergunta` sem o segredo
- **THEN** a resposta é 401 e nenhum runtime recebe o pedido

### Requirement: Espaço fechado sobe sem janela

Um pedido encaminhado a um espaço sem runtime SHALL subir o runtime dele sem janela e SHALL esperar até 10 segundos. Se a subida falhar, `POST /runs` e `POST /runs/{agentId}` SHALL responder 502 «A run não começou.». O runtime sem janela SHALL encerrar depois de 10 minutos sem pedido e sem run em curso. Uma run em curso SHALL NOT ser interrompida por ociosidade. Abrir a janela desse espaço SHALL usar o runtime que já está no ar.

#### Scenario: Prompt num espaço fechado

- **WHEN** Orion está fechado e o celular envia `POST /runs` para Orion
- **THEN** o runtime de Orion sobe sem janela e a resposta é 201

#### Scenario: Ocioso

- **WHEN** o runtime de Orion está sem janela, sem run em curso e sem pedido há 10 minutos
- **THEN** ele encerra

#### Scenario: Run longa

- **WHEN** o runtime de Orion está sem janela com uma run em curso há mais de 10 minutos
- **THEN** ele continua até a run terminar

### Requirement: Credencial interna

O runtime de um espaço SHALL escutar só em `127.0.0.1` e SHALL recusar com 401 todo pedido sem a credencial interna dele, salvo `/mcp/retorno`, que SHALL ser conferido pelo `state` do login pendente. O guia SHALL trocar o segredo do celular pela credencial do runtime ao encaminhar. O runtime SHALL NOT receber o segredo do celular. A credencial SHALL ficar em arquivo `0600` e SHALL NOT aparecer no celular, na tela nem no log.

#### Scenario: Pedido local sem credencial

- **WHEN** um processo local posta `/aplicativo/fechar` no runtime de Acme sem a credencial
- **THEN** a resposta é 401 e o runtime continua no ar

#### Scenario: Pedido encaminhado

- **WHEN** o guia encaminha um pedido do celular ao runtime
- **THEN** o pedido traz a credencial interna
- **THEN** o pedido não traz o segredo do celular

#### Scenario: Retorno do login MCP

- **WHEN** o navegador volta a `/mcp/retorno` com o `state` do login pendente
- **THEN** o login termina sem credencial interna

### Requirement: Chave fora do guia

O guia SHALL NOT ler `accounts.json` nem a chave da plataforma. As respostas que o guia devolve SHALL NOT conter a chave, a credencial interna nem o segredo do celular.

#### Scenario: Resposta encaminhada

- **WHEN** o celular recebe qualquer resposta pelo guia
- **THEN** o corpo não contém a chave da plataforma nem a credencial interna

### Requirement: O contrato do celular não muda

As rotas `GET /pastas`, `GET /conversas`, `GET /comandos`, `POST /runs`, `GET /runs/{agentId}/{runId}`, `POST /runs/{agentId}`, `POST /runs/{agentId}/{runId}/cancel`, `GET /modelos` e `POST /modelos` SHALL manter o caminho, o corpo, os campos e os códigos de hoje. O segredo SHALL continuar em `Authorization: Bearer`. Pedido sem o segredo SHALL ter 401. Rota desconhecida com o segredo SHALL ter 204 com corpo vazio.

#### Scenario: Mesmo corpo

- **WHEN** o celular pede `GET /runs/{agentId}/{runId}` pelo guia
- **THEN** o corpo tem uma linha JSON por evento com `kind`, `text`, `name` e `state`, como antes

#### Scenario: Rota desconhecida

- **WHEN** o celular pede um caminho que não é rota, com o segredo
- **THEN** a resposta é 204 com corpo vazio

### Requirement: Espaço descontinuado fora do celular

O guia SHALL deixar o espaço com `provider` `claude` fora de `GET /pastas`, `GET /conversas` e `GET /modelos`, e SHALL NOT subir o runtime dele. `POST /runs` com o nome desse espaço e as rotas de um agente dele SHALL responder `409` em texto, dizendo que o provedor foi descontinuado. Os outros espaços SHALL continuar iguais.

#### Scenario: Listas sem o legado

- **WHEN** há um espaço Cursor e um espaço descontinuado com `conversations.json` e `modelos.json`, e o celular pede pastas, conversas e modelos
- **THEN** as três respostas trazem só o que é do espaço Cursor

#### Scenario: Run recusada

- **WHEN** o celular pede `POST /runs` com o nome do espaço descontinuado
- **THEN** a resposta é `409` e nenhum runtime sobe
