## ADDED Requirements

### Requirement: Context Usage só com o que se conta

O menu Context Usage SHALL mostrar apenas linhas com fonte, todas com o rótulo precedido de «~»: Conversation (texto do fio, chars/4), Rules (texto das regras enviado na run, chars/4), Skills (texto que a run recebe das skills, chars/4) e Summarized conversation (texto-resumo, chars/4). System prompt, Tool definitions, Subagents e a base de MCP SHALL NOT ter constante: sem fonte, a linha SHALL NOT aparecer, e uma linha com zero tokens SHALL NOT aparecer. O limite SHALL vir só do parâmetro `context` do modelo escolhido. Sem esse parâmetro, o menu SHALL mostrar «~N tokens» sem percentual, o anel SHALL ficar vazio e SHALL NOT haver limite padrão. Com o parâmetro, o percentual SHALL ser calculado sobre esse limite. No espaço Claude o menu SHALL NOT mostrar número. Um chat novo, sem mensagem do usuário, SHALL continuar a dizer «Sem uso ainda».

#### Scenario: Só as linhas contáveis

- **WHEN** a conversa tem uma mensagem do usuário de 400 caracteres, o modelo escolhido tem o parâmetro `context` e o menu é aberto
- **THEN** a linha «~Conversation» mostra cerca de 100 tokens
- **THEN** o menu não tem System prompt, Tool definitions nem Subagents
- **THEN** o percentual é calculado sobre o limite do parâmetro `context`

#### Scenario: Modelo sem limite

- **WHEN** o modelo escolhido não tem o parâmetro `context` e a conversa tem mensagens
- **THEN** o menu diz «~N tokens» sem percentual
- **THEN** o anel está vazio e nenhum limite padrão é usado
- **WHEN** o modelo escolhido passa a ter o parâmetro `context`
- **THEN** o menu mostra o percentual sobre esse limite

#### Scenario: Espaço Claude

- **WHEN** o espaço é Claude e a pessoa aciona o anel de contexto
- **THEN** o menu não mostra número, percentual nem linhas de consumo

### Requirement: Context Usage com tokens reais do SDK (ponto a confirmar)

Quando `run.conversation()` ou um evento da bridge entregar `used_tokens` e `max_tokens` (`tokenDetails`), o menu Context Usage SHALL usar esse par como total e como limite, sem «~» no total, e as linhas por categoria SHALL passar a ser o detalhe. Sem esses valores, o menu SHALL seguir «Context Usage só com o que se conta», sem nenhuma mudança. O percentual SHALL NOT sair de `TokenUsage`, que é gasto por turno e não ocupação.

#### Scenario: SDK entrega os tokens

- **WHEN** o SDK falso entrega `used_tokens` e `max_tokens` para a conversa
- **THEN** o menu mostra o total sem «~» e o percentual `used_tokens / max_tokens`
- **THEN** as linhas contáveis aparecem como detalhe

#### Scenario: SDK não entrega

- **WHEN** o SDK falso não entrega `tokenDetails`
- **THEN** o menu mostra o mesmo que em «Context Usage só com o que se conta»
- **THEN** `TokenUsage` da run não é usado como ocupação

### Requirement: Rascunho por aba

Cada aba SHALL guardar o texto digitado e não enviado, no webview, com `getState` e `setState` e com debounce, por id do agente. Ao trocar de aba, a tela SHALL salvar o texto da aba que sai e SHALL carregar o da aba que entra, sem vazar o texto de uma para a outra. O rascunho SHALL sobreviver a recarregar o webview. O rascunho SHALL NOT ir ao backend, ao celular, a `conversations.json`, ao arquivo de conversa nem aos logs. Enviar, fechar a aba ou apagar a conversa SHALL descartar o rascunho dessa aba.

#### Scenario: Troca de aba não vaza

- **WHEN** a pessoa digita «abc» na aba A, troca para a aba B e volta para a A
- **THEN** a aba B mostra o compositor vazio
- **THEN** a aba A mostra «abc»

#### Scenario: Rascunho não sai do webview

- **WHEN** a pessoa digita um texto na aba A sem enviar
- **THEN** nenhuma requisição ao processo leva esse texto
- **THEN** `conversations.json` e o arquivo da conversa não têm esse texto

#### Scenario: Fechar a aba descarta

- **WHEN** a aba A tem rascunho e a pessoa a fecha
- **THEN** o estado do webview não guarda mais o rascunho dessa aba
- **WHEN** a pessoa reabre essa conversa pelo histórico
- **THEN** o compositor começa vazio

### Requirement: Editar e reenviar trunca o fio

A mensagem do usuário SHALL ter a ação «Editar», visível ao passar o ponteiro. Acionada, a mensagem SHALL virar um campo de edição no lugar do balão, com o texto «Edit message...» como dica. Enter SHALL enviar o texto editado e Esc SHALL cancelar, restaurando o balão original. Enviar SHALL truncar o fio a partir dessa mensagem, inclusive ela, e a run SHALL recomeçar com o texto editado como mensagem do usuário. O texto original SHALL NOT permanecer no fio.

#### Scenario: Edição no lugar

- **WHEN** a pessoa aciona «Editar» numa mensagem do usuário
- **THEN** o balão vira um campo com o texto atual e a dica «Edit message...»
- **WHEN** a pessoa aciona Esc
- **THEN** o balão original volta com o texto inalterado e nada é enviado

#### Scenario: Enviar trunca

- **WHEN** o fio tem quatro mensagens do usuário, a pessoa edita a segunda e aciona Enter
- **THEN** o fio perde a segunda mensagem e tudo o que vinha depois dela
- **THEN** o fio mostra o texto editado e uma run nova em Trabalhando

### Requirement: Editar recusado

A ação de editar SHALL ficar desabilitada com a run em curso na conversa, e o backend SHALL recusar a ação `edit` com o aviso «Pare a run antes de editar». A ação `edit` SHALL levar o índice da linha e o texto original da linha; se o texto da linha nesse índice não bater, o backend SHALL recusar com o aviso «O fio mudou» e SHALL NOT truncar. Durante um `edit` em andamento, Parar SHALL continuar aceito.

#### Scenario: Run em curso

- **WHEN** a run da conversa está em curso
- **THEN** o botão «Editar» está desabilitado
- **WHEN** a ação `edit` chega ao backend com a run em curso
- **THEN** o aviso é «Pare a run antes de editar» e o fio não muda

#### Scenario: O fio mudou

- **WHEN** a ação `edit` chega com um índice cujo texto original já não é o da linha
- **THEN** o aviso é «O fio mudou»
- **THEN** o fio não é truncado

### Requirement: Editar no Cursor local recomeça num agente novo

No espaço Cursor, como o SDK não tem rewind, editar uma mensagem SHALL abrir um agente novo semeado com o fio truncado: o primeiro prompt SHALL levar as mensagens anteriores à editada como transcrição de texto e, depois, o texto editado, e a transcrição SHALL NOT aparecer como linha do fio. O `agentId` SHALL mudar, e a aba e a entrada do histórico SHALL seguir a conversa, religadas ao id novo. A conversa antiga SHALL NOT ficar duplicada na lista de conversas. Editar a primeira mensagem SHALL abrir um agente novo limpo, sem transcrição. Esta regra não contradiz «Histórico e permanência»: a proibição de agente novo com o texto antigo colado vale só para continuar depois de reiniciar o processo.

#### Scenario: Agente novo semeado

- **WHEN** a conversa Cursor tem três trocas e a pessoa edita a terceira mensagem do usuário
- **THEN** o porto abre um agente com `agentId` diferente do anterior
- **THEN** o primeiro prompt traz as duas primeiras trocas como texto e depois o texto editado
- **THEN** o fio não mostra a transcrição como linha

#### Scenario: Aba, histórico e celular seguem a conversa

- **WHEN** a edição abriu o agente novo
- **THEN** a mesma aba passa ao `agentId` novo e o histórico tem uma única entrada para a conversa
- **THEN** a próxima listagem do celular traz o id novo e não traz o antigo

#### Scenario: Primeira mensagem

- **WHEN** a pessoa edita a primeira mensagem do usuário
- **THEN** o agente novo abre só com o texto editado, sem transcrição

### Requirement: Editar no espaço Claude usa fork_session (ponto a confirmar)

No espaço Claude, editar uma mensagem SHALL retomar a sessão com `fork_session=True`, `resume_session_at` no uuid da mensagem anterior à editada e `resume_drops_turn` no uuid do prompt editado. O uuid de cada mensagem do usuário e do assistente SHALL ser guardado na linha do fio e SHALL NOT ir ao celular nem aos logs.

#### Scenario: Fork pela mensagem anterior

- **WHEN** a pessoa edita uma mensagem numa conversa Claude e o SDK falso aceita `fork_session`
- **THEN** a retomada recebe `fork_session=True` e os uuid da mensagem anterior e do prompt editado
- **THEN** o fio fica truncado e a run recomeça com o texto editado

#### Scenario: uuid fica no servidor

- **WHEN** a run Claude grava o uuid de uma mensagem
- **THEN** a resposta ao celular e o log não trazem esse uuid

### Requirement: Resumir a conversa local

O compositor SHALL reconhecer `/summarize` e `/compact`, e o menu `/` SHALL ter o item «Summarize», que SHALL chamar `summarize()` do agente local sem enviar mensagem. O resultado SHALL entrar no fio como uma linha `summary` com o texto-resumo, e a linha «Summarized conversation» do Context Usage SHALL passar a ter o tamanho desse texto. Com a run em curso na conversa, o pedido SHALL ser recusado com mensagem. Numa conversa sem mensagens, resumir SHALL NOT fazer nada e SHALL NOT abrir run.

#### Scenario: Resumir

- **WHEN** a conversa local tem mensagens, está parada e a pessoa envia `/summarize`
- **THEN** o fio recebe uma linha `summary` com o texto-resumo e nenhuma mensagem do usuário é adicionada
- **THEN** o Context Usage mostra «~Summarized conversation» com o tamanho do resumo

#### Scenario: Run em curso

- **WHEN** a run da conversa está em curso e a pessoa envia `/compact`
- **THEN** a resposta é uma recusa com mensagem e o SDK não é chamado

#### Scenario: Conversa vazia

- **WHEN** a conversa não tem mensagens e a pessoa envia `/summarize`
- **THEN** nada é chamado no SDK, o fio não muda e nenhuma run abre

### Requirement: Summarize indisponível no Claude

Num espaço Claude, o item «Summarize» do menu `/` SHALL ficar desabilitado, com o motivo visível, e `/summarize` e `/compact` SHALL NOT chamar o adaptador Claude.

#### Scenario: Espaço Claude

- **WHEN** o espaço é Claude e a pessoa abre o menu `/`
- **THEN** «Summarize» aparece desabilitado com o motivo
- **WHEN** a pessoa envia `/summarize`
- **THEN** a resposta diz que não há resumo neste espaço e o adaptador Claude não é chamado

### Requirement: Restore checkpoint no espaço Claude (ponto a confirmar)

No espaço Claude, as runs SHALL abrir com `enable_file_checkpointing=True` e a mensagem do usuário SHALL ter a ação «Restore checkpoint», que SHALL chamar `rewind_files` com o uuid dessa mensagem. A ação SHALL ser recusada com a run em curso.

#### Scenario: Restaurar

- **WHEN** a conversa Claude está parada e a pessoa aciona «Restore checkpoint» numa mensagem do usuário
- **THEN** o SDK falso recebe `rewind_files` com o uuid dessa mensagem
- **THEN** a run abriu com o checkpoint de arquivos habilitado

#### Scenario: Run em curso

- **WHEN** a run Claude está em curso e a ação chega ao backend
- **THEN** a resposta é uma recusa com mensagem e `rewind_files` não é chamado

### Requirement: Checkpoint indisponível no Cursor

No espaço Cursor, «Restore checkpoint» SHALL ficar desabilitado com o motivo «O SDK não oferece checkpoint», e o backend SHALL NOT chamar o SDK por essa ação.

#### Scenario: Espaço Cursor

- **WHEN** o espaço é Cursor e a pessoa abre as ações de uma mensagem do usuário
- **THEN** «Restore checkpoint» aparece desabilitado com o motivo «O SDK não oferece checkpoint»
- **WHEN** a ação `restore` chega ao backend
- **THEN** a resposta é uma recusa com esse motivo e o SDK não é chamado

### Requirement: Payload só com o que mudou

O documento de topo da tela SHALL trazer só os campos de topo cuja assinatura mudou desde o `rev` que o cliente informou (candidatos: `models`, `modes`, `slash`, `search`, `tabs`, `history`, `steps`, `contextUsage`, `placeholder`, `emptyText`, `modelsLabel`). Os campos voláteis (`working`, `header`, `sendLabel`, `asking`, `error`, `runError`, `notice`, `refused`, `focused`, `rev`) SHALL ir sempre. Na tela, campo ausente SHALL significar «igual ao anterior». Um cliente sem `rev` SHALL receber todos os campos.

#### Scenario: Só o que mudou

- **WHEN** o cliente pede com o `rev` atual e só `contextUsage` mudou
- **THEN** o documento traz `contextUsage` e os campos voláteis
- **THEN** `models`, `modes`, `slash` e `tabs` estão ausentes

#### Scenario: Ausente é igual

- **WHEN** a tela recebe um documento sem o campo `models`
- **THEN** a tela mantém a lista de modelos que já mostrava

#### Scenario: Cliente sem rev

- **WHEN** o cliente pede sem `rev`
- **THEN** o documento traz todos os campos de topo

## MODIFIED Requirements

### Requirement: Context Usage sem conversa

O menu Context Usage SHALL NOT mostrar percentual, tokens nem linhas de consumo enquanto a conversa em foco não tiver mensagem do usuário. Nesse estado o menu SHALL dizer «Sem uso ainda» e o anel SHALL ficar vazio. Com a primeira mensagem, o menu SHALL mostrar as linhas contáveis de «Context Usage só com o que se conta», com «~».

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo e aciona o anel de contexto
- **THEN** o menu diz «Sem uso ainda» e não mostra percentual, tokens nem linhas
- **THEN** o anel está vazio

#### Scenario: Primeira mensagem

- **WHEN** a conversa tem a primeira mensagem do usuário
- **THEN** o menu mostra «~Conversation» e as outras linhas que tenham fonte, todas com «~»
- **THEN** o menu não mostra System prompt, Tool definitions nem Subagents

### Requirement: Histórico e permanência

O histórico SHALL listar as conversas do espaço, inclusive aba já fechada, e SHALL reabrir o fio. Cada mudança do fio SHALL gravar só a conversa alterada, em `espacos/<id>/conversations/<agentId>.json`, no máximo uma vez por segundo, no fim de cada run e ao fechar, com troca atômica por arquivo. O índice `espacos/<id>/conversations.json` SHALL trazer os metadados de cada conversa (o id do agente, o espaço, o `cwd` e os `dirs` em que nasceu, e a conta) e SHALL ser gravado depois dos arquivos das conversas. Cada arquivo de conversa SHALL trazer o fio. Um `conversations.json` antigo, com o fio inline, SHALL continuar válido e SHALL ser convertido na primeira gravação. Falha de escrita de uma conversa SHALL manter essa conversa marcada como alterada, para a rodada seguinte, sem impedir a gravação das outras. Nenhum desses arquivos SHALL trazer a chave, o segredo, a credencial interna, o token nem o rascunho do compositor. O arquivo aberto SHALL voltar pelo workbench e SHALL NOT ser copiado nesses JSON. As conversas criadas neste editor SHALL ser as que o celular lista, continua e para em Diretório local, pelo guia. O celular SHALL NOT abrir o arquivo. O chat já aberto no editor do Cursor SHALL NOT entrar nessa lista. Quando o runtime encerra e sobe de novo, a continuação SHALL usar o mesmo agente já salvo, no `cwd` em que nasceu, e SHALL NOT abrir um agente novo com o texto antigo colado. Essa proibição vale só para continuar depois de reiniciar o processo; a edição de mensagem no Cursor local está em «Editar no Cursor local recomeça num agente novo».

#### Scenario: Aba fechada

- **WHEN** a pessoa escolhe no histórico uma conversa cuja aba foi fechada
- **THEN** a aba volta com o fio que já tinha

#### Scenario: Queda do processo

- **WHEN** a run escreveu um texto e o runtime cai sem fechar a janela
- **THEN** o arquivo dessa conversa em `espacos/<id>/conversations/` já tem esse texto

#### Scenario: Processo sobe de novo

- **WHEN** a conversa foi salva, o runtime encerrou, subiu de novo e o celular manda outra mensagem nesse agente
- **THEN** o id do agente é o mesmo, lido do índice `conversations.json` do espaço
- **THEN** a run retoma no `cwd` em que a conversa nasceu

#### Scenario: Conversa sem segredo

- **WHEN** o fio é gravado
- **THEN** o índice tem o id do agente, o espaço e a conta, e o arquivo da conversa tem o fio
- **THEN** a chave e a credencial interna não estão em nenhum dos arquivos

#### Scenario: Só a conversa alterada

- **WHEN** o espaço tem duas conversas e só o fio da primeira mudou
- **THEN** só o arquivo da primeira conversa e o índice são regravados
- **THEN** o arquivo da segunda conversa não é tocado

#### Scenario: Arquivo antigo inline

- **WHEN** o espaço tem um `conversations.json` antigo, com o fio de cada conversa inline
- **THEN** as conversas abrem com o fio que tinham
- **THEN** a primeira gravação converte para um arquivo por conversa e o índice

#### Scenario: Falha de disco mantém a marca

- **WHEN** a escrita do arquivo de uma conversa falha com `OSError` e depois volta a funcionar
- **THEN** a conversa continua marcada como alterada
- **THEN** a rodada seguinte a grava
