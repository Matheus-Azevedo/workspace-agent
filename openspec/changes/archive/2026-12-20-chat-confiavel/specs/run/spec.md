## ADDED Requirements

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

Toda chamada do processo ao SDK (`open`, `resume`, `send`, `steer`, `cancel`) SHALL ter prazo. O prazo esgotado SHALL responder erro de prazo e SHALL NOT bloquear outras conversas. O lock do listener SHALL NOT ficar preso em chamada ao SDK: com a bridge pendurada, Parar e o envio numa outra aba SHALL responder dentro do próprio prazo.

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

## MODIFIED Requirements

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
