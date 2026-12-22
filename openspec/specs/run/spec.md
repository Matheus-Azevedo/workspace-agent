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

Cancelar a run em `running` SHALL pedir o cancelamento ao porto e SHALL esperar o término confirmado pelo SDK, com prazo. Confirmado, SHALL responder 200 com estado `cancelled`, SHALL liberar a run, SHALL descartar a fila «Na fila» dessa conversa e marcar isso no fio, SHALL limpar o estado dessa run no porto e SHALL NOT retomar essa run. Sem confirmação no prazo, SHALL responder 504 com mensagem e a run SHALL continuar `running`, podendo ser cancelada de novo. Outro prompt no mesmo agente SHALL criar outra run.

#### Scenario: Run cancelada

- **WHEN** o celular cancela a run em `running` e o SDK confirma o término
- **THEN** a resposta é 200 e o estado é `cancelled`
- **THEN** uma leitura seguinte dessa run traz o estado `cancelled` e não abre outra run

#### Scenario: Continuação depois do cancelamento

- **WHEN** a run foi cancelada e o celular envia outro prompt no mesmo agente
- **THEN** a resposta é 201 e o id da run é outro

#### Scenario: Cancelar sem confirmação

- **WHEN** o SDK não confirma o término dentro do prazo
- **THEN** a resposta é 504 com mensagem e a run continua `running`
- **THEN** cancelar de novo é aceito

#### Scenario: Fila descartada ao cancelar

- **WHEN** a conversa tem mensagens «Na fila» e a run é cancelada
- **THEN** a fila é descartada e o fio diz que a fila foi descartada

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

### Requirement: Adaptador pelo espaço

O runtime de um espaço SHALL montar um adaptador só, pelo provedor gravado em `espaco.json`: o do Cursor para `cursor` e o do Claude para `claude`. `Runs` SHALL falar só com esse adaptador. Uma conversa restaurada cujo id não é do adaptador do espaço SHALL responder que o agente salvo não foi encontrado e SHALL NOT chamar o adaptador. O domínio SHALL NOT importar nenhum dos dois SDKs.

#### Scenario: Espaço Claude

- **WHEN** o runtime do espaço Claude Pesquisa sobe e a pessoa envia um prompt
- **THEN** o adaptador Claude abre a run
- **THEN** o adaptador do Cursor não existe nesse runtime

#### Scenario: Conversa de outro provedor

- **WHEN** `conversations.json` de um espaço Claude tem uma conversa `agent-…` e a pessoa envia texto nela
- **THEN** a resposta é 404 e diz que o agente salvo não foi encontrado
- **THEN** o adaptador Claude não é chamado

### Requirement: Várias runs no espaço Claude

As regras de entrega da spec `run` SHALL valer para o espaço Claude: com uma run em `running`, `steer` SHALL mandar o texto à mesma sessão, `queue` SHALL guardar o texto até a run terminar e `parallel` SHALL abrir outra sessão Claude com 201, sem parar a anterior. Cada agente SHALL usar o próprio cliente. Sem chave na conta do espaço, a run SHALL NOT começar.

#### Scenario: Paralelo no Claude

- **WHEN** uma run Claude está em `running` e a pessoa envia noutra conversa do mesmo espaço
- **THEN** a resposta é 201 com outro agente `claude-…`
- **THEN** a primeira run continua em `running`

#### Scenario: Espaço sem conta

- **WHEN** o espaço Claude ficou sem conta e chega um `POST /runs` para ele
- **THEN** a resposta é 409 e diz que uma run local não começa
- **THEN** o adaptador Claude não é chamado

### Requirement: Celular na mesma API

O celular SHALL listar, continuar e parar as conversas Claude pelas mesmas rotas, encaminhadas pelo guia ao espaço. O runtime de um espaço Claude SHALL guardar a lista Claude em `modelos.json`, e `GET /modelos` SHALL trazer esses modelos na lista unida, com a forma da resposta de hoje: os modelos Claude com `parameters` vazio e `choice.id` igual a `auto` para Padrão. Um chat novo aberto pelo celular SHALL usar a escolha do celular só quando o espaço tem esse modelo; senão, a escolha do espaço. A resposta SHALL NOT trazer a chave nem o provedor de autenticação.

#### Scenario: Lista do celular

- **WHEN** o celular autenticado pede a lista de conversas e há uma conversa Claude num espaço
- **THEN** ela aparece com id do agente, o nome do espaço como pasta e o estado
- **THEN** a resposta não contém a chave

#### Scenario: Modelos no celular

- **WHEN** há um espaço Claude e um espaço Cursor com listas guardadas e o celular autenticado pede `GET /modelos`
- **THEN** a resposta é 200 com os modelos Claude, de `parameters` vazio, e os do Cursor
- **THEN** não é 409

#### Scenario: Modelo Claude num espaço Cursor

- **WHEN** o celular escolhe um modelo Claude e abre um chat novo num espaço Cursor
- **THEN** a run abre no Cursor com a escolha do espaço
- **THEN** a resposta é 201

### Requirement: Best-of-n pelo provedor

`/best-of-n` SHALL criar um checkout a cada modelo da lista do provedor do espaço.

#### Scenario: Best-of-n no espaço Claude

- **WHEN** o espaço é Claude e a pessoa envia `/best-of-n`
- **THEN** cada checkout leva o id de um modelo Claude
- **THEN** nenhum checkout leva um modelo do Cursor

### Requirement: Falha da run diz o motivo

Quando a run termina em erro, o fio da conversa SHALL receber uma linha de erro com o motivo dado pelo SDK (`error_message`), o `error_code` e o `request_id`, quando existirem. Essa linha SHALL ser gravada com a conversa e SHALL continuar no fio depois de reiniciar o processo. O estado final da run SHALL vir de `run.wait()`. A mensagem SHALL NOT conter chave, segredo nem o prompt.

#### Scenario: Run termina em erro

- **WHEN** o SDK termina a run com `error_message` e `request_id`
- **THEN** o fio tem uma linha de erro com esse motivo e esse `request_id`
- **THEN** reiniciar o processo e reabrir a conversa mostra a mesma linha

#### Scenario: Exceção no stream

- **WHEN** a leitura da run lança uma exceção tipada do SDK
- **THEN** o fio tem uma linha de erro com a mensagem própria desse tipo e a run SHALL NOT ficar em `running`

### Requirement: Erros do SDK com mensagem própria

`open`, `send`, `steer` e `cancel` SHALL distinguir chave inválida, limite de uso, agente ocupado, falha de rede e prazo esgotado, cada um com a sua mensagem em português. O limite de uso SHALL incluir quando tentar de novo se o SDK der `retry_after`. A frase «A run não começou.» SHALL valer só para a falha que não cabe em nenhum desses tipos. `steer` recusado por limite SHALL dizer que a mensagem não entrou.

#### Scenario: Limite de uso

- **WHEN** o SDK responde limite de uso com `retry_after`
- **THEN** a resposta do envio traz a mensagem de limite e o tempo de espera
- **THEN** a run não é aberta

#### Scenario: Chave inválida

- **WHEN** o SDK recusa a chave
- **THEN** a resposta diz que a chave foi recusada e SHALL NOT repetir a chave

### Requirement: Chamada ao SDK com prazo

Toda chamada do processo ao SDK (`open`, `resume`, `send`, `steer`, `cancel`, `summarize`, `reattach` e `rewind`) SHALL ter prazo. O prazo esgotado SHALL responder erro de prazo e SHALL NOT bloquear outras conversas. O lock do listener SHALL NOT ficar preso em chamada ao SDK: com a bridge pendurada, Parar e o envio numa outra aba SHALL responder dentro do próprio prazo.

#### Scenario: Bridge pendurada

- **WHEN** uma chamada ao SDK numa conversa não responde dentro do prazo
- **THEN** essa chamada responde erro de prazo
- **THEN** Parar noutra conversa responde sem esperar a primeira

### Requirement: Bridge morta é relançada

Quando a bridge de uma conta e pasta morrer ou perder a conexão, o processo SHALL descartar essa bridge e lançar outra. A operação SHALL ser repetida uma única vez só quando for `cancel` ou quando a falha ocorreu antes de a chamada chegar à bridge (no lançamento). `send`, `steer` e a falha de `open` ou `resume` depois de a chamada ter chegado à bridge SHALL NOT repetir sozinhos. Falhando de novo, o erro SHALL aparecer com a mensagem de rede. Duas abas abrindo a mesma conta e pasta ao mesmo tempo SHALL NOT lançar duas bridges.

#### Scenario: Bridge caiu

- **WHEN** a bridge do slot morreu e a pessoa abre um agente nesse slot
- **THEN** uma bridge nova sobe e o agente abre sem reiniciar o app

#### Scenario: Abrir não duplica

- **WHEN** a bridge cai depois de o `open` ter chegado a ela
- **THEN** o erro de rede aparece e nenhum segundo agente é aberto sozinho

#### Scenario: Envio não repete

- **WHEN** a bridge cai durante `send`
- **THEN** o fio mostra o erro de rede e o pedido SHALL NOT ser enviado uma segunda vez sozinho

### Requirement: Gravação da conversa sobrevive a erro de disco

Falha de escrita (`OSError`) ao gravar conversas SHALL ser registrada no log sem o conteúdo da conversa e SHALL NOT encerrar a thread de gravação, SHALL NOT subir até o chat nem até o cancelamento e SHALL NOT derrubar a resposta. A gravação SHALL tentar de novo na rodada seguinte.

#### Scenario: Disco cheio

- **WHEN** a escrita falha com `OSError` e depois volta a funcionar
- **THEN** o chat continua respondendo
- **THEN** a rodada seguinte grava a conversa

### Requirement: Cache por linha na vista do fio

A vista do fio (`thread_view`) SHALL reaproveitar o resultado de cada linha que não mudou. O resultado de uma linha SHALL ser função só do seu conteúdo (tipo, estado, texto, nome, extras e se está ao vivo); para um bloco que agrupa linhas, SHALL ser função dos itens e do passo atual. A vista com cache SHALL ser igual à vista sem cache. O texto parcial do streaming SHALL NOT ficar guardado no cache depois de a linha fechar. A linha ao vivo (a última linha real com a run em curso, e o «Pensando») SHALL NOT entrar no cache. O índice da linha `user` (`data-line`) SHALL entrar na chave.

#### Scenario: Um delta, uma linha refeita

- **WHEN** o fio tem N linhas estáveis e chega um delta de texto que altera só a última
- **THEN** a vista refaz o resultado de uma única linha
- **THEN** as outras N linhas vêm do cache

#### Scenario: Vista igual à de sem cache

- **WHEN** o mesmo fio é montado com o cache vazio e depois com o cache cheio
- **THEN** as duas vistas são iguais

### Requirement: Acordar do chat_wait coalescido

Depois de acordar por mudança, `chat_wait` SHALL esperar uma janela de 60 ms, fora da trava `_state`, para juntar as mudanças seguintes e SHALL montar o documento uma única vez. A espera SHALL NOT passar do prazo do long-poll, e cliente atrasado (revisão diferente) e `wait=false` SHALL responder na hora, sem a janela. A janela SHALL ficar no `chat_wait`: `Changes.bump` SHALL NOT mudar, porque o gravador de conversas também espera por ele.

#### Scenario: Muitas mudanças, um documento

- **WHEN** K mudanças de delta chegam dentro da janela de um `chat_wait` acordado
- **THEN** `chat_document` é chamado uma única vez para esse `chat_wait`
- **THEN** o documento traz o resultado de todas as K mudanças

#### Scenario: Latência limitada

- **WHEN** uma única mudança acorda o `chat_wait`
- **THEN** a resposta sai em até a janela de 60 ms mais o tempo de montar o documento
- **THEN** o gravador de conversas é acordado por cada `bump`, sem esperar a janela

### Requirement: E/S de editor_document fora da trava

`editor_document` SHALL NOT fazer E/S de disco com a trava `_state` presa. A leitura de comandos `/`, de regras, de skills, de servidores MCP, da lista de modelos e do período de uso SHALL ser lida fora da trava e guardada por 2 s, com invalidação por ação (`model`, `param`, `rescope`, `apply_settings` e a carga dos modelos); uma leitura começada antes da invalidação SHALL NOT guardar o resultado velho. `editor_act` SHALL rodar a ação com a trava e montar o documento depois de soltá-la. `send`, `create`, `summarize` e `edit` SHALL NOT ler a lista de modelos com a trava presa: SHALL usar a última leitura. O gravador de conversas SHALL NOT rodar com `_state` presa: o fim da run só marca a conversa e acorda a thread do gravador. A trava SHALL continuar sem ser retida em chamada ao SDK.

#### Scenario: Leitura pendurada não trava o cancelar

- **WHEN** a leitura dos comandos de uma conversa fica pendurada no disco falso
- **THEN** cancelar a run de outra conversa responde dentro do próprio prazo
- **THEN** o envio noutra aba responde sem esperar essa leitura

#### Scenario: Nenhuma E/S com a trava

- **WHEN** `editor_document` monta o documento
- **THEN** a leitura de comandos, regras, skills, servidores e modelos não roda com `_state` presa

### Requirement: summarize no porto do SDK

O porto SHALL expor `summarize` do agente local, que SHALL chamar `summarize()` do SDK com prazo, ler o stream de `SDKSummaryMessage` e devolver o texto do `result`, que `Runs` SHALL gravar como linha `summary` no fio. O prazo SHALL ser de 120 s (a extensão espera 180 s). Resumo vazio ou com erro SHALL virar «O resumo não veio. Tente de novo.». Conversa sem mensagem do usuário SHALL responder 200 sem chamar o SDK. O espaço Claude SHALL recusar com 422. `Runs.summarize` SHALL usar `_inflight` e `_io()` como o `send`, SHALL ser recusado com run em curso, e SHALL NOT barrar o cancelar. `ConfigurationError` (agente de nuvem) e `BadRequestError` (antes de haver conversa salva) SHALL virar uma mensagem própria em português e SHALL NOT gravar linha no fio. A mensagem SHALL NOT conter chave, segredo nem o texto da conversa. O adaptador Claude SHALL NOT ter `summarize`.

#### Scenario: Resumo gravado

- **WHEN** o SDK falso emite `SDKSummaryMessage` com um `result`
- **THEN** o fio recebe uma linha `summary` com esse texto
- **THEN** nenhuma run nova abre e nenhuma mensagem do usuário é adicionada

#### Scenario: Erros tipados do SDK

- **WHEN** o SDK falso levanta `ConfigurationError`
- **THEN** a resposta traz a mensagem de que o resumo não vale para esse agente e o fio não muda
- **WHEN** o SDK falso levanta `BadRequestError`
- **THEN** a resposta traz a mensagem de que ainda não há conversa a resumir e o fio não muda

#### Scenario: Prazo

- **WHEN** `summarize()` não responde dentro do prazo
- **THEN** a resposta é erro de prazo
- **THEN** cancelar noutra conversa responde sem esperar o resumo

### Requirement: Offset de cada evento gravado

A leitura da run SHALL consumir `run.events()` e SHALL guardar o `offset` do último evento tratado, como texto opaco que só é devolvido ao SDK, e o `pull` SHALL entregá-lo junto com as linhas (o offset entregue SHALL NOT passar das linhas entregues). O índice da conversa em disco SHALL trazer o `runId` e o `offset` só enquanto o estado for `running`; estado terminal SHALL apagá-lo. O offset SHALL NOT ser interpretado nem ir ao celular ou ao log. Uma conversa sem `offset` gravado SHALL seguir como antes, sem reanexar.

#### Scenario: Offset gravado

- **WHEN** o SDK falso emite eventos com `offset` e a conversa é gravada
- **THEN** o registro da conversa tem o `runId` e o `offset` do último evento
- **THEN** o corpo da API para o celular não traz o `offset`

#### Scenario: Registro sem offset

- **WHEN** o processo sobe com uma conversa gravada sem `offset`
- **THEN** nenhuma tentativa de reanexar é feita para essa conversa

### Requirement: Reanexar a run ao subir o processo

Ao subir, `restore` SHALL NOT trocar `running` por `finished` sem saber o estado real: para a conversa com `offset`, numa porta com `reattach` (Cursor), SHALL só marcá-la «a reanexar», sem chamar o SDK. `Runs.reattach()` SHALL rodar depois, numa thread daemon, e SHALL chamar `resume` do agente (o SDK fecha a órfã em `resume`), obter a run por `client.get_run` e chamar `observe(after_offset=...)` uma única vez, pelo mesmo `_read`, passando pelo mesmo lock de pull por run e pela mesma `_arm`: nunca SHALL existir um segundo consumidor do stream da mesma run. Run terminal SHALL reproduzir o que faltou no fio e SHALL fixar o estado real (`finished`, `error` ou `cancelled`). Falha de rede ou de prazo SHALL tentar até 3 vezes, com recuo de 2 s e de 5 s; esgotadas as tentativas, ou em outra falha, a run SHALL ir a `error` com «Não foi possível reconectar a esta run depois de reiniciar.». Enquanto a run está «a reanexar», o cancelar SHALL responder 409 com «Reconectando a run. Tente de novo em instantes.». O espaço Claude, sem `observe`, e a conversa sem `offset` SHALL manter o comportamento atual (`running` vira `finished`).

#### Scenario: Run terminal

- **WHEN** o processo sobe com uma conversa em `running` gravada e o SDK falso informa a run como terminal, com eventos depois do `offset`
- **THEN** o fio recebe os eventos que faltavam e o estado é o real, não `finished` por padrão
- **THEN** `observe` foi chamado uma vez com o `offset` gravado

#### Scenario: Um só consumidor

- **WHEN** o reanexar e uma leitura da mesma run disputam o lock de pull
- **THEN** só um consumidor do stream roda por vez para essa run
- **THEN** `observe` não abre um segundo stream

#### Scenario: Espaço Claude

- **WHEN** o processo sobe com uma conversa Claude gravada
- **THEN** o reanexar não é chamado e o comportamento é o de antes

### Requirement: Run órfã vira cancelada com nota (ponto a confirmar)

Quando o SDK fechar como órfã a run local cujo processo dono não está vivo, o estado mostrado SHALL ser `cancelled` com a nota «A run perdeu o processo dono ao reiniciar e foi cancelada.» no fio, e SHALL NOT ser `running`. O comportamento da bridge (se sobrevive ao reinício do processo, se o `observe` repete texto já mostrado, o status de uma run sem dono, o `observe` de run de nuvem e o fechamento do stream depois do `CancelRun`) SHALL ser confirmado com o SDK real antes de se prometer mais do que o estado final.

#### Scenario: Run sem dono

- **WHEN** o SDK falso fecha a run como órfã («Closed an orphaned local run») ao reanexar
- **THEN** o estado é `cancelled` e o fio traz a nota de que a run perdeu o processo dono
- **THEN** a conversa aceita outro prompt como uma run nova

### Requirement: Editar trunca o fio e descarta a fila

A ação `edit` SHALL remover do fio e do quadro (`board`) a linha editada e todas as seguintes. No Cursor local, SHALL abrir um agente novo, semeado com as mensagens anteriores em texto (`Runs._seeds`, só em memória), trocar o agente no quadro mantendo a posição da aba e do foco e marcar o antigo em `Runs.retired`, de modo que o gravador o tire do índice e apague o arquivo dele; responde 201 com o `agentId` novo. Falha do SDK ao abrir o agente novo SHALL deixar a conversa como estava. No espaço Claude SHALL recusar com 422 enquanto o fork da sessão for ponto a confirmar. A fila `pending_followups` SHALL ser descartada, e o fio SHALL dizer «Fila descartada». Um fio truncado em memória SHALL NOT voltar na gravação seguinte. A recusa com run em curso e a recusa por fio mudado estão em `chat-do-editor`.

#### Scenario: Fio e gravação truncados

- **WHEN** a ação `edit` aceita trunca uma conversa de quatro mensagens do usuário na segunda
- **THEN** o fio em memória e o arquivo da conversa em disco têm as linhas anteriores à editada e a mensagem editada, sem as que vinham depois
- **THEN** o agente antigo sai do índice e o arquivo dele é apagado
- **THEN** reiniciar o processo e reabrir a conversa não traz as linhas removidas

#### Scenario: Fila descartada

- **WHEN** a conversa tem mensagens «Na fila» e a ação `edit` é aceita
- **THEN** a fila é descartada e o fio diz «Fila descartada»
- **THEN** o flush da fila não abre run no fim da run nova
