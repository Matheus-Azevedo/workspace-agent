## ADDED Requirements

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

## MODIFIED Requirements

### Requirement: Chamada ao SDK com prazo

Toda chamada do processo ao SDK (`open`, `resume`, `send`, `steer`, `cancel`, `summarize`, `reattach` e `rewind`) SHALL ter prazo. O prazo esgotado SHALL responder erro de prazo e SHALL NOT bloquear outras conversas. O lock do listener SHALL NOT ficar preso em chamada ao SDK: com a bridge pendurada, Parar e o envio numa outra aba SHALL responder dentro do próprio prazo.

#### Scenario: Bridge pendurada

- **WHEN** uma chamada ao SDK numa conversa não responde dentro do prazo
- **THEN** essa chamada responde erro de prazo
- **THEN** Parar noutra conversa responde sem esperar a primeira
