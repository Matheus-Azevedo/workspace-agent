# run

## Purpose

O celular lista as pastas, cria o agente local, acompanha, continua e cancela.

## Requirements

### Requirement: Domínio não chama o SDK

O domínio SHALL registrar agente, run, estado e linhas sem importar o SDK, sem abrir socket e sem ler chave ou segredo. Quem chama o porto SHALL ser o caso de uso.

#### Scenario: Registro sem SDK

- **WHEN** o caso de uso registra uma run pelo porto
- **THEN** o domínio não importa o SDK e nenhum socket foi aberto pelo domínio

### Requirement: Celular lê a lista

A escuta da casa do guia SHALL devolver um item por espaço, com `name` igual ao nome do espaço e `path` igual à raiz principal, a quem apresentar o segredo. O corpo SHALL NOT conter o segredo nem a chave da plataforma.

#### Scenario: Lista autenticada

- **WHEN** o celular pede `GET /pastas` com o segredo
- **THEN** a resposta é 200 e o corpo traz o nome e a raiz principal de cada espaço
- **THEN** o corpo não contém o segredo

### Requirement: Sem chave a run não começa

Sem chave gravada, `POST /runs` com o segredo SHALL responder 409, SHALL dizer que uma run local não começa e SHALL NOT chamar o porto.

#### Scenario: Pedido sem chave

- **WHEN** não há chave gravada e o celular envia `POST /runs` com o segredo, uma pasta da lista e um prompt
- **THEN** a resposta é 409 e diz que uma run local não começa
- **THEN** o porto não é chamado

### Requirement: Pasta da lista

`POST /runs` SHALL recusar nome que não é espaço e espaço cuja raiz principal deixou de ser diretório, sem chamar o porto e sem alterar os espaços. Diretório não principal que deixou de existir SHALL ficar fora dos `dirs` dessa run, e a run SHALL abrir.

#### Scenario: Nome ausente

- **WHEN** o celular pede uma run com um nome que não é espaço
- **THEN** a resposta é 404 e diz que essa pasta não está na lista
- **THEN** o porto não é chamado

#### Scenario: Diretório ausente

- **WHEN** o nome é de um espaço e a raiz principal não é um diretório
- **THEN** a resposta é 404 e diz que essa pasta não existe
- **THEN** o porto não é chamado

### Requirement: Agente local na pasta

Com chave gravada e espaço válido, `POST /runs` SHALL abrir o agente no runtime do espaço, com `cwd` na raiz principal, `dirs` nos outros diretórios e o prompt, e SHALL responder 201 com o id do agente, o id da run e o estado `running`. A resposta SHALL NOT conter a chave, o segredo, a credencial interna nem o token da bridge. O porto SHALL receber runtime local, a conta do espaço e o modelo escolhido no espaço, e SHALL NOT receber runtime de nuvem.

#### Scenario: Run criada

- **WHEN** há chave gravada e o celular envia um espaço com dois diretórios e um prompt
- **THEN** a resposta é 201 e traz o id do agente, o id da run e o estado `running`
- **THEN** o porto recebe `cwd` na raiz principal, `dirs` no outro diretório, o prompt e a conta do espaço, sem runtime de nuvem
- **THEN** a resposta não contém a chave nem o segredo

### Requirement: Comandos da pasta

`GET /comandos?pasta=` com o nome de um espaço e o segredo SHALL listar os arquivos `.cursor/commands/*.md` de todos os diretórios do espaço e os de `~/.cursor/commands/` desta máquina. Cada item SHALL trazer o nome e a descrição, e SHALL NOT trazer o corpo do comando. Se o mesmo nome existir no espaço e na máquina, vale o do espaço. Nomes repetidos entre diretórios SHALL ser separados pelo nome do projeto. Um prompt que é exatamente esse nome SHALL ir para a run como o corpo do arquivo. O texto guardado na conversa SHALL continuar sendo o que a pessoa digitou.

#### Scenario: Lista sem o corpo

- **WHEN** um diretório do espaço tem um comando `/opsx-fluxo` com descrição e corpo
- **THEN** `GET /comandos` do espaço traz o nome e a descrição, sem o corpo

#### Scenario: Comandos de dois diretórios

- **WHEN** um diretório tem `/deploy` e o outro tem `/teste`
- **THEN** `GET /comandos` do espaço traz os dois

#### Scenario: A run recebe o corpo

- **WHEN** o celular envia `/opsx-fluxo` nesse espaço
- **THEN** a run recebe o corpo do arquivo e a conversa guarda `/opsx-fluxo`

### Requirement: Prompt vazio

Prompt vazio SHALL ser recusado sem chamar o porto.

#### Scenario: Prompt em branco

- **WHEN** o celular envia `POST /runs` com o prompt vazio
- **THEN** a resposta é 400 e diz para informar o prompt
- **THEN** o porto não é chamado

### Requirement: Acompanhar em linhas

`GET /runs/{agentId}/{runId}` SHALL escrever uma linha JSON por evento de todas as runs desse agente, na ordem em que foram criadas: o prompt enviado, o texto do assistente, a ferramenta com nome e estado, e o estado da run por último. O log SHALL registrar método, caminho e status, e SHALL NOT incluir prompt, chave, segredo nem token da bridge.

#### Scenario: Linhas da run

- **WHEN** o celular pede a run criada e o porto emite texto, uma ferramenta e o estado `finished`
- **THEN** a primeira linha é o prompt, depois vêm o texto, o nome e o estado da ferramenta, e a última linha é o estado `finished`
- **THEN** o log é método, caminho e status, sem o prompt e sem o segredo

### Requirement: Uma conversa por agente

`GET /conversas` SHALL devolver um item por agente, com a run mais recente desse agente. Dois prompts no mesmo agente SHALL NOT criar dois itens.

#### Scenario: Segundo prompt na mesma lista

- **WHEN** o mesmo agente recebe um segundo prompt depois da primeira run terminar
- **THEN** `GET /conversas` traz um item, com o id da run mais recente

### Requirement: Continuação no mesmo agente

`POST /runs/{agentId}` SHALL enviar o prompt ao mesmo agente e SHALL devolver uma run nova quando a anterior já não está em `running`.

#### Scenario: Outro prompt

- **WHEN** a run anterior terminou e o celular envia outro prompt nesse agente
- **THEN** a resposta é 201, o id do agente é o mesmo e o id da run é outro

### Requirement: Várias runs e steer na mesma conversa

Um envio na conversa cuja run está em `running` SHALL aceitar `delivery` `steer` (padrão), `queue` ou `parallel`. Com `steer`, o envio SHALL chamar `steer` dessa run: a resposta atual cede e outro agente SHALL NOT ser aberto. Com `queue`, o texto SHALL entrar em `pending_followups` sem chamar `steer` e SHALL marcar a linha como Na fila; ao terminar a run, o flush SHALL abrir a próxima run no mesmo agente. Com `parallel`, o envio SHALL abrir outro agente e outra run com 201 e a run anterior SHALL continuar. Se a conta ou o adaptador recusar o `steer`, a resposta SHALL dizer que a mensagem não entrou e SHALL NOT abrir outro agente. Com uma run em `running`, `POST /runs` (ou o envio noutra conversa) SHALL abrir outro agente e outra run com 201. A run anterior SHALL continuar. O app SHALL NOT responder 409 por já existir uma run. Se a conta ou o SDK recusar de facto a segunda run, a tela SHALL mostrar essa recusa. Cada conta e cada pasta SHALL ter o seu cliente. Com duas runs ao mesmo tempo, operações de um agente SHALL usar o cliente desse agente.

#### Scenario: Direcionar

- **WHEN** a run ainda está em `running` e a mesma conversa envia outro texto
- **THEN** o texto entra nessa run
- **THEN** a resposta não é 409
- **THEN** outro agente não é aberto

#### Scenario: Enfileirar

- **WHEN** a run ainda está em `running` e a mesma conversa envia com `delivery` `queue`
- **THEN** o texto fica na fila sem chamar steer
- **THEN** a linha marca Na fila
- **THEN** ao terminar a run, o texto abre outra run no mesmo agente

#### Scenario: Paralelo no mesmo pedido

- **WHEN** a run ainda está em `running` e a mesma conversa envia com `delivery` `parallel`
- **THEN** a resposta é 201 com o agente novo
- **THEN** a run anterior continua `running`

#### Scenario: Steer recusado

- **WHEN** a run ainda está em `running`, a mesma conversa envia outro texto e a conta recusa o steer
- **THEN** a resposta diz que a mensagem não entrou
- **THEN** outro agente não é aberto

#### Scenario: Segunda run enquanto outra trabalha

- **WHEN** a run ainda está em `running` e chega um pedido de abrir outro agente
- **THEN** a resposta é 201 com o agente novo
- **THEN** a run anterior continua `running`

### Requirement: Ambiente de sessão nos MCP stdio

A run SHALL entregar a cada MCP stdio o ambiente da sessão gráfica do processo (`DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `PATH`) quando existirem. O `env` gravado no servidor SHALL sobrescrever só as chaves que define. O app SHALL NOT gravar essas variáveis em `mcp.json` nem mostrá-las na tela ou no log. `probe_stdio` e a config da run SHALL ver o mesmo ambiente de sessão efectivo.

#### Scenario: Stdio sem env próprio

- **WHEN** o processo tem `DISPLAY` e `WAYLAND_DISPLAY` e a run monta um stdio sem `env` próprio
- **THEN** a config enviada ao SDK inclui esses nomes

#### Scenario: Env gravado ganha só a chave

- **WHEN** o servidor define `DISPLAY` próprio e a sessão tem `WAYLAND_DISPLAY`
- **THEN** a config usa o `DISPLAY` do servidor e mantém `WAYLAND_DISPLAY`

### Requirement: Cancelar termina a run

Cancelar a run em `running` SHALL pedir o cancelamento ao porto, SHALL responder 200 com estado `cancelled` e SHALL NOT retomar essa run. Outro prompt no mesmo agente SHALL criar outra run.

#### Scenario: Run cancelada

- **WHEN** o celular cancela a run em `running`
- **THEN** a resposta é 200 e o estado é `cancelled`
- **THEN** uma leitura seguinte dessa run traz o estado `cancelled` e não abre outra run

#### Scenario: Continuação depois do cancelamento

- **WHEN** a run foi cancelada e o celular envia outro prompt no mesmo agente
- **THEN** a resposta é 201 e o id da run é outro

### Requirement: Run que já terminou não cancela

Cancelar uma run que não está em `running` SHALL responder 409 e SHALL dizer que essa run já não pode ser cancelada.

#### Scenario: Cancelamento tardio

- **WHEN** o celular cancela uma run já em `finished`
- **THEN** a resposta é 409 e diz que essa run já não pode ser cancelada

### Requirement: Pedido sem segredo

Pedido da run sem o segredo SHALL ser recusado e SHALL NOT chamar o porto.

#### Scenario: Sem segredo

- **WHEN** o celular envia `POST /runs` sem o segredo
- **THEN** a resposta é 401
- **THEN** o porto não é chamado
