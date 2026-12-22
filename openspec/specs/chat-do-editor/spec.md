# chat-do-editor

## Purpose

O chat da metade do editor é o das conversas nascidas neste processo. O celular lista, continua e para essas conversas pela mesma API. O desenho permanece o de `docs/design/editor.html`.

## Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` à risca. Ordem, cópia, cores e o que cada clique abre SHALL ser os desse arquivo. Dado fictício do desenho SHALL NOT virar nome fixo de produto.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML
- **THEN** a tela construída fica igual ao HTML

### Requirement: Chat como o Cursor

O chat SHALL usar abas, com uma conversa visível. No fim da faixa, mais SHALL ficar na frente do ícone de histórico. Mais SHALL abrir outra aba. Fechar SHALL fechar só aquela aba. O compositor SHALL ter o pedido, o modo, o modelo e o envio. Com a run parada, enviar SHALL continuar o mesmo agente. Com a run em curso na conversa em foco, enviar (Enter ou o botão de enviar) SHALL enfileirar: o texto fica para depois da run sem chamar `steer`, marcado Na fila, e o fio SHALL continuar em Trabalhando. Alt+Enter SHALL direcionar essa run chamando `steer`: a mensagem entra nela, a resposta atual cede e outro agente SHALL NOT ser aberto nessa conversa. O compositor SHALL NOT ter menu de modos de envio; outra run em paralelo se abre por outra aba. A mensagem que ainda espera na fila SHALL ter a ação «Enviar já», que a tira da fila e a direciona pelo mesmo `steer`; acionada quando o pedido já saiu da fila, SHALL NOT fazer nada. Ao sair da fila no fim da run, a mensagem SHALL perder a marca Na fila e passar a ser a mensagem da run que a atende. Com a run em curso, a mensagem em processamento (a última fora da fila) SHALL ter no balão o botão Parar, no lugar de «Editar», com o mesmo efeito do Parar do compositor. O envio em curso SHALL NOT receber a recusa de run já existente. Se a conta recusar o `steer`, a tela SHALL dizer isso e SHALL NOT tratar a mensagem como entregue. Com uma conversa a trabalhar, enviar noutra aba (ou Novo chat) SHALL abrir outro agente e outra run. Parar SHALL cancelar só a run da conversa em foco; as outras SHALL continuar. Cada aba em curso SHALL mostrar o próprio Trabalhando. O menu slash SHALL seguir o estado da conversa em foco e SHALL poder abrir numa conversa parada mesmo com outra a trabalhar. Cada conta SHALL ter o seu cliente do SDK. Trocar de conta ou de pasta SHALL NOT reutilizar o cliente da primeira run. Com duas runs ao mesmo tempo, cada agente SHALL usar o cliente da sua conta e pasta. Enquanto a run trabalha, o fio SHALL receber os eventos na hora e SHALL mostrar Trabalhando, o passo que está acontecendo e o texto à medida que chega. O fio SHALL NOT esperar a run acabar para mostrar esse texto. O passo concluído SHALL permanecer na lista. Ao terminar, Trabalhando SHALL recolher em Pensou. O modo SHALL abrir Agente, Plan, Debug e Ask. O modelo SHALL abrir a busca, Auto e os modelos da conta, com os parâmetros do modelo marcado. O comando `/` chamado no fio SHALL aparecer como o chip amarelo do Cursor (não com a cor de link). Os links do fio SHALL usar a cor `textLink` do tema, sem sublinhado em repouso e com sublinhado no hover.

#### Scenario: Modo

- **WHEN** a pessoa aciona Agente
- **THEN** o menu mostra Agente, Plan, Debug e Ask
- **THEN** escolher um modo troca o nome do botão

#### Scenario: Enfileirar enquanto trabalha

- **WHEN** a run está em curso e a pessoa envia outra mensagem com Enter
- **THEN** a mensagem fica na fila sem chamar steer
- **THEN** o fio marca Na fila, com «Enviar já», e segue em Trabalhando
- **THEN** outro agente não é aberto

#### Scenario: Direcionar a run em curso

- **WHEN** a run está em curso e a pessoa envia outra mensagem com Alt+Enter
- **THEN** essa mensagem entra na run em curso
- **THEN** o fio marca Direcionamento e segue em Trabalhando
- **THEN** outro agente não é aberto

#### Scenario: Enviar já um pedido da fila

- **WHEN** a pessoa aciona «Enviar já» numa mensagem Na fila
- **THEN** ela sai da fila e entra na run em curso, uma só vez
- **THEN** as outras mensagens continuam na fila

#### Scenario: Parar pelo balão

- **WHEN** a run está em curso e a pessoa aciona Parar no balão da mensagem em processamento
- **THEN** só a run dessa conversa é cancelada
- **THEN** o botão sai do balão e «Editar» volta

#### Scenario: Conta recusa o direcionamento

- **WHEN** a run está em curso, a pessoa direciona uma mensagem e a conta recusa o steer
- **THEN** a tela diz que a mensagem não entrou
- **THEN** outro agente não é aberto

#### Scenario: Fio ao vivo

- **WHEN** a run emite texto ou um passo antes de terminar
- **THEN** o fio mostra esse texto ou esse passo na hora

#### Scenario: Andamento

- **WHEN** a run está em curso
- **THEN** o fio mostra Trabalhando, o passo atual em andamento e o texto que já chegou
- **WHEN** a pessoa para na conversa em foco
- **THEN** só essa run deixa de estar em curso e o botão dessa aba volta a enviar

#### Scenario: Segunda aba enquanto outra trabalha

- **WHEN** uma conversa tem run em curso e a pessoa envia noutra aba
- **THEN** abre outro agente e outra run
- **THEN** a run anterior continua
- **THEN** cada aba mostra o próprio Trabalhando

#### Scenario: Chip de comando e links

- **WHEN** a pessoa enviou `/comando` ou há um link no fio
- **THEN** o comando aparece como chip amarelo do Cursor
- **THEN** o link usa a cor textLink sem sublinhado em repouso e com sublinhado no hover

#### Scenario: Limite dos outros modelos

- **WHEN** o consumo dos outros modelos da conta em uso esgotou e o modelo marcado não é Auto nem Composer
- **THEN** o compositor passa a Composer
- **THEN** o chat avisa que trocou para o Composer porque o limite dos outros modelos acabou
- **THEN** o aviso tem a mesma largura do compositor
- **THEN** Mais uso abre https://cursor.com/dashboard?tab=spending
- **THEN** dispensar o aviso deixa o modelo em Composer

#### Scenario: Sem consumo

- **WHEN** Auto e Composer e os outros modelos estão esgotados
- **THEN** o chat diz que não há consumo e oferece a conta em cursor.com
- **THEN** um modelo nomeado não começa
- **THEN** Auto e Composer ainda enviam

#### Scenario: Modelo

- **WHEN** a pessoa aciona o modelo
- **THEN** o painel tem a busca, Auto e o modelo marcado com os parâmetros dele
- **THEN** o painel abre Fast, Context, Effort e Model ao lado, como no Cursor

#### Scenario: Context Usage

- **WHEN** a pessoa aciona o anel de contexto no compositor
- **THEN** o menu Context Usage mostra a ocupação entregue pelo SDK ou, sem ela, a estimativa

#### Scenario: Voice Input

- **WHEN** a pessoa aciona o microfone no compositor
- **THEN** a gravação mostra onda, timer, cancelar e confirmar
- **THEN** confirmar transcreve o áudio e põe o texto no pedido
- **THEN** Ctrl+Shift+Space liga e desliga o ditado

#### Scenario: Start voice chat

- **WHEN** o agente está parado e o pedido está vazio
- **THEN** o lugar do Enviar mostra Start voice chat
- **WHEN** a pessoa inicia a chamada
- **THEN** a fala vira pedido enviado e a resposta pode ser lida em voz alta
- **THEN** Hang up encerra a chamada

### Requirement: Mensagens do chat

O chat SHALL mostrar os mesmos tipos de mensagem do Cursor. O pedido SHALL poder ter código curto. O pensamento SHALL ficar recolhido e SHALL abrir ao clique. A resposta SHALL renderizar markdown: ênfase, lista, código em linha, bloco com a linguagem e Copiar, tabela e citação de arquivo e linha. A citação SHALL abrir o arquivo. A ferramenta SHALL aparecer numa linha, com a conta de linhas quando edita, e SHALL marcar falha, chamada MCP e imagem gerada. Pensamento, plano, pergunta e a conta de linhas SHALL vir dos eventos da run, não de uma linha só com nome e estado. O plano SHALL ser um cartão com o nome e Construir na mesma linha e as tarefas abaixo, com o passo feito e o passo em andamento. A imagem gerada SHALL aparecer como prévia no fio. A pergunta SHALL oferecer alternativas, Outro, Pular e Continuar. Continuar SHALL gravar a alternativa escolhida. O fio SHALL rolar dentro da metade. A barra da direita do fio SHALL ser a do Cursor no Dark+: 10px, sem trilho, com o polegar arredondado em `#79797966`. Ao passar o ponteiro o polegar SHALL ir para `#646464b3`. Ao arrastar SHALL ir para `#bfbfbf66`. SHALL NOT ser a barra do sistema. O aviso de troca de modelo SHALL ter a mesma largura do compositor, com o mesmo recuo lateral.

#### Scenario: Barra do fio

- **WHEN** a conversa passa da altura do fio
- **THEN** a barra da direita é fina, sem trilho, com o polegar arredondado
- **THEN** não é a barra do sistema

#### Scenario: Markdown e plano

- **WHEN** a pessoa abre a conversa do health check
- **THEN** vê lista, tabela, bloco de código e o plano com Construir

#### Scenario: Pergunta

- **WHEN** a pessoa escolhe uma alternativa e aciona Continuar
- **THEN** a conversa mostra a alternativa escolhida

### Requirement: Subagentes no fio

O fio SHALL mostrar cada subagente (ferramenta `task`) como um bloco próprio, com título, tipo, modelo, estado (rodando, concluído, em segundo plano, erro ou interrompido) e duração, quando o SDK os entrega. O bloco SHALL abrir com o prompt recolhido, o relatório final em markdown e o erro. Subagentes consecutivos SHALL ficar agrupados. O celular SHALL NOT receber o prompt nem o relatório.

#### Scenario: Paralelo

- **WHEN** o agente dispara dois subagentes seguidos
- **THEN** o fio mostra o grupo «2 subagentes», cada um com o próprio estado e o spinner enquanto roda

#### Scenario: Expandido

- **WHEN** a pessoa abre um subagente e o fio atualiza
- **THEN** o bloco continua aberto, com o prompt e o relatório

#### Scenario: Interrompido

- **WHEN** a run termina sem o fim de um subagente
- **THEN** o bloco mostra Interrompido, sem spinner

### Requirement: Terminais da run

Cada comando que o agente roda SHALL aparecer no fio como um bloco de terminal: «>_» com a descrição ou o comando no cabeçalho e, recolhível, o comando com a cauda da saída (no máximo 8000 caracteres), que SHALL crescer enquanto o comando roda. Código de saída diferente de zero e erro SHALL aparecer em vermelho. O celular SHALL NOT receber o comando nem a saída. Acima do compositor, uma faixa recolhível SHALL listar os terminais ativos («N terminais rodando» ou «N terminais em segundo plano»), cada um com «Parar», e SHALL sumir sem terminais. Em segundo plano é o processo de um comando que já voltou e segue vivo; só é reconhecido no Linux, e só se descender da ponte do SDK da conversa ou herdar o ambiente dela. A lista vai no campo `terminals` do documento, com assinatura própria como os outros campos do topo.

#### Scenario: Rodando

- **WHEN** o agente roda um comando
- **THEN** o bloco mostra a saída à medida que chega e a faixa mostra o terminal
- **THEN** «Parar» avisa que para a run e a cancela

#### Scenario: Segundo plano com Parar

- **WHEN** o comando volta, deixa um processo vivo e a pessoa aciona «Parar» na faixa
- **THEN** o processo recebe SIGTERM no grupo dele e, se seguir vivo depois de 3 s, SIGKILL
- **THEN** a run em curso, se houver, continua

#### Scenario: Parar fora da árvore recusado

- **WHEN** o alvo não descende da ponte nem herdou o ambiente dela, está no grupo da ponte ou do app, já saiu ou teve o pid reusado
- **THEN** nenhum sinal é enviado e a tela diz que o terminal já terminou

### Requirement: Dono da conversa

Cada conversa SHALL nascer no espaço da janela, com a conta do espaço, o `cwd` na raiz principal e os `dirs` nos outros diretórios. Uma conversa SHALL NOT mudar de espaço, de conta nem de `cwd`. As abas e o histórico SHALL ser só os do espaço. Um chat novo SHALL nascer no espaço da janela. Sair ou apagar a conta, no Início, SHALL deixar as conversas no disco do espaço. A mesma conta que entra de novo SHALL achar essas conversas.

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo na janela de Neoron
- **THEN** esse chat é do espaço Neoron, com a conta de Neoron

#### Scenario: Dois espaços abertos

- **WHEN** Neoron e Inova estão abertos
- **THEN** o histórico de Neoron não mostra as conversas de Inova

#### Scenario: Conta apagada

- **WHEN** a pessoa apaga, no Início, a conta de um espaço
- **THEN** as conversas desse espaço continuam no disco
- **THEN** o espaço não abre run até receber uma conta

### Requirement: Histórico e permanência

O histórico SHALL listar as conversas do espaço, inclusive aba já fechada, e SHALL reabrir o fio. Cada mudança do fio SHALL gravar só a conversa alterada, em `espacos/<id>/conversations/<nome>.json` com `{agentId, thread}`, no máximo uma vez por segundo, no fim de cada run e ao fechar, com troca atômica por arquivo (tmp, fsync, replace). O `<nome>` SHALL ser o `agentId` quando ele só tiver letras, dígitos, ponto, sublinhado e hífen (até 120 caracteres, sem começar por ponto); senão SHALL ser `x-` mais os 32 primeiros caracteres do SHA-256 do `agentId`, e o nome SHALL NOT sair da pasta. O índice `espacos/<id>/conversations.json` SHALL trazer os metadados de cada conversa (o id do agente, o `runId`, o espaço, o `cwd` e os `dirs` em que nasceu, a conta e o `threadFile`) e SHALL ser gravado depois dos arquivos das conversas. O índice SHALL trazer o `offset` da run só enquanto o estado for `running`. Cada arquivo de conversa SHALL trazer o fio. Um `conversations.json` antigo, com o fio inline, SHALL continuar válido e SHALL ser convertido na primeira gravação. Arquivo de conversa ausente SHALL abrir a conversa com o fio vazio; arquivo corrompido (JSON inválido, bytes fora do UTF-8 ou de outro `agentId`) SHALL ser renomeado para `<nome>.corrompido` e a conversa SHALL abrir com o fio vazio; erro de leitura passageiro SHALL deixar a conversa fora daquela subida, com o arquivo intacto. Os arquivos das conversas aposentadas (`Runs.retired`) SHALL ser apagados por último. Uma versão anterior do app que leia o índice novo SHALL ver as conversas sem o fio, e os arquivos SHALL continuar intactos. Falha de escrita de uma conversa SHALL manter essa conversa marcada como alterada, para a rodada seguinte, sem impedir a gravação das outras. Nenhum desses arquivos SHALL trazer a chave, o segredo, a credencial interna, o token nem o rascunho do compositor. O arquivo aberto SHALL voltar pelo workbench e SHALL NOT ser copiado nesses JSON. As conversas criadas neste editor SHALL ser as que o celular lista, continua e para em Diretório local, pelo guia. O celular SHALL NOT abrir o arquivo. O chat já aberto no editor do Cursor SHALL NOT entrar nessa lista. Quando o runtime encerra e sobe de novo, a continuação SHALL usar o mesmo agente já salvo, no `cwd` em que nasceu, e SHALL NOT abrir um agente novo com o texto antigo colado. Essa proibição vale só para continuar depois de reiniciar o processo; a edição de mensagem no Cursor local está em «Editar no Cursor local recomeça num agente novo».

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
- **THEN** só o arquivo da primeira conversa é regravado (o índice só se um metadado mudou)
- **THEN** o arquivo da segunda conversa não é tocado

#### Scenario: Arquivo antigo inline

- **WHEN** o espaço tem um `conversations.json` antigo, com o fio de cada conversa inline
- **THEN** as conversas abrem com o fio que tinham
- **THEN** a primeira gravação converte para um arquivo por conversa e o índice

#### Scenario: Falha de disco mantém a marca

- **WHEN** a escrita do arquivo de uma conversa falha com `OSError` e depois volta a funcionar
- **THEN** a conversa continua marcada como alterada
- **THEN** a rodada seguinte a grava

#### Scenario: Nome seguro

- **WHEN** o `agentId` tem barra ou começa por ponto
- **THEN** o arquivo da conversa é `x-<sha256>.json` dentro de `conversations/`

#### Scenario: Arquivo corrompido

- **WHEN** o arquivo de uma conversa tem JSON inválido
- **THEN** ele vira `<nome>.corrompido` e a conversa abre com o fio vazio
- **THEN** a gravação seguinte não apaga o arquivo guardado à parte

#### Scenario: Versão anterior do app

- **WHEN** uma versão anterior do app lê o índice novo
- **THEN** ela vê as conversas sem o fio
- **THEN** os arquivos em `conversations/` ficam intactos

### Requirement: Erro da run como no Cursor

Quando a run termina em erro, a tela SHALL mostrar o erro como o Cursor: um aviso ancorado acima do compositor da conversa em foco, com a largura do compositor e o mesmo componente do aviso de troca de modelo. O aviso SHALL ter título, a mensagem com o motivo, o botão de dispensar e uma linha de ações. Na linha de ações, «Tentar de novo» SHALL ficar à direita como ação primária e «Copiar pedido (<id>)» SHALL ficar à esquerda como ação de texto, quando o erro trouxer `request_id`. «Copiar pedido» SHALL virar «Copiado!» por dois segundos. «Tentar de novo» SHALL reenviar o último pedido da conversa no mesmo agente. O erro SHALL ser gravado com a conversa: reabrir a conversa SHALL mostrar o aviso de novo até a pessoa dispensar ou enviar outro pedido. O erro da run SHALL NOT aparecer só como aviso passageiro do editor. O aviso SHALL NOT pintar o fundo de vermelho.

#### Scenario: Run falhou

- **WHEN** a run termina em erro com um motivo
- **THEN** o aviso aparece acima do compositor com o título, o motivo e «Tentar de novo»
- **THEN** Trabalhando recolhe e o botão volta a enviar

#### Scenario: Tentar de novo

- **WHEN** a pessoa aciona «Tentar de novo»
- **THEN** o último pedido da conversa é enviado de novo no mesmo agente
- **THEN** o aviso some

#### Scenario: Copiar pedido

- **WHEN** o erro traz `request_id` e a pessoa aciona «Copiar pedido»
- **THEN** o id vai para a área de transferência e o botão mostra «Copiado!» por dois segundos

#### Scenario: Dispensar e reabrir

- **WHEN** a pessoa dispensa o aviso
- **THEN** ele some e não volta ao reabrir a conversa
- **WHEN** a pessoa reabre uma conversa cujo erro não foi dispensado
- **THEN** o aviso aparece de novo

### Requirement: Conexão caída visível

Quando a tela não alcança o processo, ela SHALL mostrar a linha de status «Reconectando…» no fio, no lugar do Trabalhando, com Parar disponível, e SHALL NOT ficar só em Trabalhando. A linha SHALL sumir quando a conexão voltar. Se a reconexão falhar repetidamente, a tela SHALL mostrar o aviso acima do compositor com o título «Falha de conexão», a mensagem para verificar a rede e a ação «Tentar de novo». Um envio que não chegou SHALL devolver o texto ao compositor e SHALL remover a mensagem otimista do fio, dizendo que não foi enviado. Parar e resposta a pergunta que não chegaram SHALL avisar. As requisições da extensão ao processo SHALL ter prazo.

#### Scenario: Processo fora do ar

- **WHEN** o processo não responde enquanto a run está em Trabalhando
- **THEN** o fio mostra a linha «Reconectando…»
- **WHEN** o processo volta
- **THEN** a linha some e o fio mostra o estado real da run

#### Scenario: Reconexão falha repetidamente

- **WHEN** as tentativas de reconectar falham repetidas vezes
- **THEN** o aviso acima do compositor diz «Falha de conexão» e oferece «Tentar de novo»

#### Scenario: Envio não chegou

- **WHEN** a pessoa envia e a requisição falha
- **THEN** o texto volta ao compositor
- **THEN** o fio não mantém a mensagem otimista
- **THEN** a tela diz que a mensagem não foi enviada

#### Scenario: Parar não chegou

- **WHEN** a pessoa aciona Parar e a requisição falha
- **THEN** a tela avisa que não parou e o botão Parar continua disponível

### Requirement: Context Usage sem conversa

O menu Context Usage SHALL NOT mostrar percentual, tokens nem linhas de consumo enquanto a conversa em foco não tiver mensagem do usuário. Nesse estado o menu SHALL dizer «Sem uso ainda» e o anel SHALL ficar vazio. Com a primeira mensagem, o menu SHALL mostrar as linhas de «Context Usage com as categorias do Cursor».

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo e aciona o anel de contexto
- **THEN** o menu diz «Sem uso ainda» e não mostra percentual, tokens nem linhas
- **THEN** o anel está vazio

#### Scenario: Primeira mensagem

- **WHEN** a conversa tem a primeira mensagem do usuário e o SDK não entregou a ocupação
- **THEN** o menu mostra «~Conversation» e as outras linhas que tenham fonte, todas com «~»
- **THEN** o menu não mostra System prompt nem Subagent definitions

### Requirement: Context Usage com as categorias do Cursor

O menu Context Usage SHALL usar as linhas do cartão do Cursor, em inglês e nesta ordem: System prompt (cinza), Tool definitions (roxo), Rules (verde), Skills (amarelo), MCP & dynamic tools (rosa), Subagent definitions (azul) e Conversation (laranja). Uma linha com zero tokens SHALL NOT aparecer, e nenhuma linha SHALL ter valor constante. SHALL NOT haver linha «Summarized conversation».

Sem a ocupação do SDK, o menu SHALL estimar (`approx: true`, chars/4), com «~» nos rótulos e no total, só o que tem texto de fonte: Tool definitions (as definições de `read_skill` e `ask_question`, sem a listagem das skills), Rules (os arquivos de `.cursor/rules` das raízes), Skills (a listagem `nome: resumo` que a run recebe), MCP & dynamic tools (os servidores MCP ligados da conta, serializados sem `env` nem `headers`) e Conversation (o texto do fio: user, assistant, thinking, tool, plan e question, sem as linhas `status`, somado ao texto da última linha `summary`). System prompt e Subagent definitions não têm fonte e SHALL NOT aparecer, salvo se um `breakdown` parcial do SDK os trouxer. O limite SHALL vir só do parâmetro `context` do modelo escolhido. Sem esse parâmetro, o menu SHALL mostrar «~N tokens» sem percentual e sem barra, o anel SHALL ficar vazio e SHALL NOT haver limite padrão. Com o parâmetro, o percentual SHALL ser calculado sobre esse limite.

#### Scenario: Só o que tem fonte

- **WHEN** a conversa tem uma mensagem do usuário de 400 caracteres, sem outras fontes, o modelo escolhido tem o parâmetro `context` e o menu é aberto
- **THEN** a linha «~Conversation» mostra cerca de 100 tokens
- **THEN** o menu não tem System prompt nem Subagent definitions
- **THEN** o percentual é calculado sobre o limite do parâmetro `context`

#### Scenario: Modelo sem limite

- **WHEN** o modelo escolhido não tem o parâmetro `context` e a conversa tem mensagens
- **THEN** o menu diz «~N tokens» sem percentual
- **THEN** o anel está vazio e nenhum limite padrão é usado
- **WHEN** o modelo escolhido passa a ter o parâmetro `context`
- **THEN** o menu mostra o percentual sobre esse limite

### Requirement: Context Usage com a ocupação entregue pelo SDK

Quando a bridge entregar a ocupação da run (`tokenDetails` ou `promptContextUsage` num `interaction_update` cru, ou a resposta de `GetPromptContextUsage`) com `used` e `max` inteiros positivos e um `breakdown` não vazio, o menu SHALL usar esses números (`approx: false`): as linhas na ordem do Cursor, sem «~» em rótulo nem total, e o percentual `used / max`. Faltando `used`, `max` ou `breakdown`, o menu SHALL estimar. O percentual SHALL NOT sair de `TokenUsage`, que é gasto por turno e não ocupação.

Com a run em curso e sem dado recebido há 30 s, o documento SHALL pedir a ocupação à bridge com prazo curto e sem a trava do estado; a falha SHALL NOT aparecer na tela nem derrubar a bridge. O último valor SHALL continuar valendo depois do fim da run, e SHALL NOT valer depois de um resumo. O `cursor-sdk` 1.5.3 não declara `GetPromptContextUsage` no `sdk.v1`: com o SDK real, o menu segue na estimativa até a bridge entregar o dado (ponto a confirmar na conta).

#### Scenario: SDK entrega a ocupação

- **WHEN** o SDK falso entrega `usedTokens`, `maxTokens` e `breakdown` para a run
- **THEN** o menu mostra System prompt e as demais categorias sem «~»
- **THEN** o percentual é `usedTokens / maxTokens`

#### Scenario: SDK não entrega

- **WHEN** a bridge não tem o RPC e nenhum evento traz `tokenDetails`
- **THEN** o menu mostra a estimativa, com «~»
- **THEN** `TokenUsage` da run não é usado como ocupação

### Requirement: Rascunho por aba

Cada aba SHALL guardar o texto digitado e não enviado, no webview, com `getState` e `setState` e com debounce de 300 ms, por id do agente, com a época do processo (porque `draft-N` reinicia com ele), validade de 24 h e no máximo 20 entradas. Ao trocar de aba, a tela SHALL salvar o texto da aba que sai e SHALL carregar o da aba que entra, sem vazar o texto de uma para a outra. O rascunho SHALL sobreviver a recarregar o webview. O rascunho SHALL NOT ir ao backend, ao celular, a `conversations.json`, ao arquivo de conversa nem aos logs. Enviar, fechar a aba (a entrada sai quando a aba deixa a lista do servidor) ou apagar a conversa SHALL descartar o rascunho dessa aba. O rascunho SHALL NOT ter indicador visível na aba.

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

A ação de editar SHALL ficar desabilitada com a run em curso na conversa, com o motivo visível (na mensagem em processamento, o botão Parar toma o lugar dela), e o backend SHALL recusar a ação `edit` com 409 e o aviso «Pare a run antes de editar». Durante um resumo, a ação SHALL ser recusada com 409 («Aguarde o resumo antes de editar»). A ação `edit` SHALL levar o índice da linha e o texto original da linha; se o texto da linha nesse índice não bater, o backend SHALL recusar com o aviso «O fio mudou» e SHALL NOT truncar. Durante um `edit` em andamento, Parar SHALL continuar aceito.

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

No espaço Cursor, como o SDK não tem rewind, editar uma mensagem SHALL abrir um agente novo semeado com o fio truncado: o primeiro prompt SHALL levar as mensagens anteriores à editada como transcrição de texto e, depois, o texto editado, e a transcrição SHALL NOT aparecer como linha do fio. O `agentId` SHALL mudar, e a aba e a entrada do histórico SHALL seguir a conversa, religadas ao id novo. A conversa antiga SHALL NOT ficar duplicada na lista de conversas: o registro do agente antigo SHALL ficar em `Runs.retired` e SHALL sair do disco. A transcrição SHALL ter no máximo 60.000 caracteres, cortando as trocas mais antigas e pondo a linha «Conversa anterior cortada» no fio; o limite é proposta, a confirmar com o SDK real (tarefa 2.12), e a transcrição SHALL NOT ser gravada. A fila «Na fila» SHALL ser descartada, com «Fila descartada» no fio. Editar a primeira mensagem SHALL abrir um agente novo limpo, sem transcrição, e SHALL trocar o título da conversa pelo texto editado. Esta regra não contradiz «Histórico e permanência»: a proibição de agente novo com o texto antigo colado vale só para continuar depois de reiniciar o processo.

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

### Requirement: Resumir a conversa local

O compositor SHALL reconhecer `/summarize` e `/compact` (Enter), e o menu `/` SHALL ter o item «Summarize», que só insere o chip (o Enter executa; `/compact` vale só digitado) e SHALL chamar `summarize()` do agente local sem enviar mensagem. Enquanto resume, o fio SHALL mostrar «Resumindo…». O resultado SHALL entrar no fio como uma linha `summary` com o texto-resumo, desenhada como o bloco recolhível «Resumo da conversa» com o tamanho em tokens, e a estimativa de «~Conversation» no Context Usage SHALL passar a somar o tamanho desse texto. A linha `summary` SHALL NOT ir ao celular. Com a run em curso na conversa, o pedido SHALL ser recusado com «Pare a run antes de resumir.». Numa conversa sem mensagens, resumir SHALL NOT fazer nada e SHALL NOT abrir run.

#### Scenario: Resumir

- **WHEN** a conversa local tem mensagens, está parada e a pessoa envia `/summarize`
- **THEN** o fio recebe uma linha `summary` com o texto-resumo e nenhuma mensagem do usuário é adicionada
- **THEN** o Context Usage soma o tamanho do resumo em «~Conversation»

#### Scenario: Run em curso

- **WHEN** a run da conversa está em curso e a pessoa envia `/compact`
- **THEN** a resposta é uma recusa com mensagem e o SDK não é chamado

#### Scenario: Conversa vazia

- **WHEN** a conversa não tem mensagens e a pessoa envia `/summarize`
- **THEN** nada é chamado no SDK, o fio não muda e nenhuma run abre

### Requirement: Payload só com o que mudou

O documento de topo da tela SHALL trazer só os campos de topo cuja assinatura mudou desde o `rev` que o cliente informou (candidatos: `models`, `modes`, `slash`, `search`, `tabs`, `history`, `steps`, `contextUsage`, `placeholder`, `emptyText`). Os campos voláteis (`working`, `header`, `sendLabel`, `asking`, `error`, `runError`, `notice`, `refused`, `focused`, `rev`) SHALL ir sempre. Na tela, campo ausente SHALL significar «igual ao anterior»; se faltar um campo sem valor guardado, a extensão SHALL pedir o documento inteiro no ciclo seguinte. Trocar de agente, de conta ou de pasta SHALL contar como mudança de todos os campos. Um cliente sem `rev`, ou com `rev` de outra época ou de outro agente, SHALL receber todos os campos.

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

### Requirement: Menu / do chat só com o Cursor

O menu `/` SHALL listar os comandos de `~/.cursor/commands` e `.cursor/commands`, as skills dos grupos Cursor, Plugin, Agente e Suas e os comandos de worktree. SHALL NOT listar nada de `.claude`. Com o mesmo nome, a pasta SHALL vencer a máquina. Tudo o que o menu lista SHALL ser expandido pelo workspace ao enviar, e a rota de comandos do celular SHALL seguir a mesma lista. O app SHALL NOT alterar nada em `.claude`.

#### Scenario: Só o Cursor

- **WHEN** a pasta tem `.claude/commands/revisar.md`, `.claude/skills/testar/SKILL.md` e `.cursor/commands/opsx-fluxo.md`
- **THEN** o menu `/` lista `opsx-fluxo` e não lista `revisar` nem `testar`
- **THEN** enviar `/revisar` vai para a run sem expansão
- **THEN** os arquivos em `.claude` continuam como estavam

### Requirement: Fio antigo com checkpoint

Uma conversa gravada com `uuid` numa linha ou com a nota de arquivos restaurados SHALL abrir sem erro. O `uuid` SHALL ser ignorado, e a nota SHALL NOT ser desenhada nem ir ao celular.

#### Scenario: Linha antiga

- **WHEN** o arquivo de uma conversa tem uma linha `user` com `uuid` e uma linha de estado `checkpoint_restored`
- **THEN** a conversa abre com as mensagens
- **THEN** a tela não mostra «Restore checkpoint» nem a nota
