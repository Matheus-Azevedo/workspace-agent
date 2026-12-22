## ADDED Requirements

### Requirement: Processo sem o claude-agent-sdk

O pacote SHALL NOT depender do `claude-agent-sdk`, e nenhum caminho do processo (runtime, guia, Início) SHALL importar `claude_agent_sdk`.

#### Scenario: Sem o pacote

- **WHEN** `claude_agent_sdk` não pode ser importado e o runtime Cursor, o runtime da extensão, o guia e o Início sobem
- **THEN** todos respondem como antes

## MODIFIED Requirements

### Requirement: Adaptador pelo espaço

O runtime de um espaço `cursor` SHALL montar um adaptador só, o do Cursor, e `Runs` SHALL falar só com ele. O espaço `claude-extension` SHALL NOT montar porta de run (ver `claude-extensao`), e o espaço descontinuado SHALL NOT subir runtime (ver `espacos`). O domínio SHALL NOT importar o SDK.

#### Scenario: Espaço Cursor

- **WHEN** o runtime de um espaço Cursor sobe e a pessoa envia um prompt
- **THEN** o adaptador do Cursor abre a run

### Requirement: Celular na mesma API

Um chat novo aberto pelo celular SHALL usar a escolha de modelo do celular só quando o espaço tem esse modelo; senão, a escolha do espaço. A resposta SHALL NOT trazer a chave nem o provedor de autenticação.

#### Scenario: Modelo que o espaço não tem

- **WHEN** o celular escolhe um modelo que a lista do espaço Cursor não tem e abre um chat novo nele
- **THEN** a run abre com a escolha do espaço
- **THEN** a resposta é 201 e não contém a chave

### Requirement: Best-of-n pelo provedor

`/best-of-n` SHALL criar um checkout a cada modelo da lista do espaço.

#### Scenario: Best-of-n no espaço Cursor

- **WHEN** a pessoa envia `/best-of-n`
- **THEN** cada checkout leva o id de um modelo da lista do Cursor

### Requirement: Chamada ao SDK com prazo

Toda chamada do processo ao SDK (`open`, `resume`, `send`, `steer`, `cancel`, `summarize` e `reattach`) SHALL ter prazo. O prazo esgotado SHALL responder erro de prazo e SHALL NOT bloquear outras conversas. O lock do listener SHALL NOT ficar preso em chamada ao SDK: com a bridge pendurada, Parar e o envio numa outra aba SHALL responder dentro do próprio prazo.

#### Scenario: Bridge pendurada

- **WHEN** uma chamada ao SDK numa conversa não responde dentro do prazo
- **THEN** essa chamada responde erro de prazo
- **THEN** Parar noutra conversa responde sem esperar a primeira

### Requirement: summarize no porto do SDK

O porto SHALL expor `summarize` do agente local, que SHALL chamar `summarize()` do SDK com prazo, ler o stream de `SDKSummaryMessage` e devolver o texto do `result`, que `Runs` SHALL gravar como linha `summary` no fio. O prazo SHALL ser de 120 s (a extensão espera 180 s). Resumo vazio ou com erro SHALL virar «O resumo não veio. Tente de novo.». Conversa sem mensagem do usuário SHALL responder 200 sem chamar o SDK. `Runs.summarize` SHALL usar `_inflight` e `_io()` como o `send`, SHALL ser recusado com run em curso, e SHALL NOT barrar o cancelar. `ConfigurationError` (agente de nuvem) e `BadRequestError` (antes de haver conversa salva) SHALL virar uma mensagem própria em português e SHALL NOT gravar linha no fio. A mensagem SHALL NOT conter chave, segredo nem o texto da conversa.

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

### Requirement: Reanexar a run ao subir o processo

Ao subir, `restore` SHALL NOT trocar `running` por `finished` sem saber o estado real: para a conversa com `offset`, numa porta com `reattach`, SHALL só marcá-la «a reanexar», sem chamar o SDK. `Runs.reattach()` SHALL rodar depois, numa thread daemon, e SHALL chamar `resume` do agente (o SDK fecha a órfã em `resume`), obter a run por `client.get_run` e chamar `observe(after_offset=...)` uma única vez, pelo mesmo `_read`, passando pelo mesmo lock de pull por run e pela mesma `_arm`: nunca SHALL existir um segundo consumidor do stream da mesma run. Run terminal SHALL reproduzir o que faltou no fio e SHALL fixar o estado real (`finished`, `error` ou `cancelled`). Falha de rede ou de prazo SHALL tentar até 3 vezes, com recuo de 2 s e de 5 s; esgotadas as tentativas, ou em outra falha, a run SHALL ir a `error` com «Não foi possível reconectar a esta run depois de reiniciar.». Enquanto a run está «a reanexar», o cancelar SHALL responder 409 com «Reconectando a run. Tente de novo em instantes.». A conversa sem `offset` SHALL manter o comportamento atual (`running` vira `finished`).

#### Scenario: Run terminal

- **WHEN** o processo sobe com uma conversa em `running` gravada e o SDK falso informa a run como terminal, com eventos depois do `offset`
- **THEN** o fio recebe os eventos que faltavam e o estado é o real, não `finished` por padrão
- **THEN** `observe` foi chamado uma vez com o `offset` gravado

#### Scenario: Um só consumidor

- **WHEN** o reanexar e uma leitura da mesma run disputam o lock de pull
- **THEN** só um consumidor do stream roda por vez para essa run
- **THEN** `observe` não abre um segundo stream

### Requirement: Editar trunca o fio e descarta a fila

A ação `edit` SHALL remover do fio e do quadro (`board`) a linha editada e todas as seguintes. No Cursor local, SHALL abrir um agente novo, semeado com as mensagens anteriores em texto (`Runs._seeds`, só em memória), trocar o agente no quadro mantendo a posição da aba e do foco e marcar o antigo em `Runs.retired`, de modo que o gravador o tire do índice e apague o arquivo dele; responde 201 com o `agentId` novo. Falha do SDK ao abrir o agente novo SHALL deixar a conversa como estava. A fila `pending_followups` SHALL ser descartada, e o fio SHALL dizer «Fila descartada». Um fio truncado em memória SHALL NOT voltar na gravação seguinte. A recusa com run em curso e a recusa por fio mudado estão em `chat-do-editor`.

#### Scenario: Fio e gravação truncados

- **WHEN** a ação `edit` aceita trunca uma conversa de quatro mensagens do usuário na segunda
- **THEN** o fio em memória e o arquivo da conversa em disco têm as linhas anteriores à editada e a mensagem editada, sem as que vinham depois
- **THEN** o agente antigo sai do índice e o arquivo dele é apagado
- **THEN** reiniciar o processo e reabrir a conversa não traz as linhas removidas

#### Scenario: Fila descartada

- **WHEN** a conversa tem mensagens «Na fila» e a ação `edit` é aceita
- **THEN** a fila é descartada e o fio diz «Fila descartada»

## REMOVED Requirements

### Requirement: Várias runs no espaço Claude

**Reason**: O provedor `claude` foi descontinuado (ADR-008).
**Migration**: As regras de várias runs da spec `run` valem para o Cursor.
