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

O chat SHALL usar abas, com uma conversa visível. No fim da faixa, mais SHALL ficar na frente do ícone de histórico. Mais SHALL abrir outra aba. Fechar SHALL fechar só aquela aba. O compositor SHALL ter o pedido, o modo, o modelo e o envio. Com a run parada, enviar SHALL continuar o mesmo agente. Com a run em curso na conversa em foco, enviar (Enter) SHALL direcionar essa run chamando `steer` da run: a mensagem entra nela, a resposta atual cede e outro agente SHALL NOT ser aberto nessa conversa. O compositor em curso SHALL oferecer Direcionar, Enfileirar e Paralelo: Enfileirar SHALL guardar o texto para depois da run sem chamar `steer` e marcar Na fila; Paralelo SHALL abrir outra aba com outro agente e outra run, mantendo a run anterior. O envio em curso SHALL NOT receber a recusa de run já existente. Se a conta recusar o `steer`, a tela SHALL dizer isso e SHALL NOT tratar a mensagem como entregue. Com uma conversa a trabalhar, enviar noutra aba (ou Novo chat) SHALL abrir outro agente e outra run. Parar SHALL cancelar só a run da conversa em foco; as outras SHALL continuar. Cada aba em curso SHALL mostrar o próprio Trabalhando. O menu slash SHALL seguir o estado da conversa em foco e SHALL poder abrir numa conversa parada mesmo com outra a trabalhar. Cada conta SHALL ter o seu cliente do SDK. Trocar de conta ou de pasta SHALL NOT reutilizar o cliente da primeira run. Com duas runs ao mesmo tempo, cada agente SHALL usar o cliente da sua conta e pasta. Enquanto a run trabalha, o fio SHALL receber os eventos na hora e SHALL mostrar Trabalhando, o passo que está acontecendo e o texto à medida que chega. O fio SHALL NOT esperar a run acabar para mostrar esse texto. O passo concluído SHALL permanecer na lista. Ao terminar, Trabalhando SHALL recolher em Pensou. O modo SHALL abrir Agente, Plan, Debug e Ask. O modelo SHALL abrir a busca, Auto e os modelos da conta, com os parâmetros do modelo marcado. O comando `/` chamado no fio SHALL aparecer como o chip amarelo do Cursor (não com a cor de link). Os links do fio SHALL usar a cor `textLink` do tema, sem sublinhado em repouso e com sublinhado no hover.

#### Scenario: Modo

- **WHEN** a pessoa aciona Agente
- **THEN** o menu mostra Agente, Plan, Debug e Ask
- **THEN** escolher um modo troca o nome do botão

#### Scenario: Direcionar a run em curso

- **WHEN** a run está em curso e a pessoa envia outra mensagem
- **THEN** essa mensagem entra na run em curso
- **THEN** o fio marca Direcionamento e segue em Trabalhando
- **THEN** outro agente não é aberto

#### Scenario: Enfileirar enquanto trabalha

- **WHEN** a run está em curso e a pessoa escolhe Enfileirar
- **THEN** a mensagem fica na fila sem chamar steer
- **THEN** o fio marca Na fila e segue em Trabalhando
- **THEN** outro agente não é aberto

#### Scenario: Paralelo enquanto trabalha

- **WHEN** a run está em curso e a pessoa escolhe Paralelo
- **THEN** abre outra aba com outro agente e outra run
- **THEN** a run anterior continua
- **THEN** o foco passa para a aba nova

#### Scenario: Conta recusa o direcionamento

- **WHEN** a run está em curso, a pessoa envia outra mensagem e a conta recusa o steer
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
- **THEN** o menu Context Usage mostra o uso estimado do fio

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

### Requirement: Conversa Claude no mesmo chat

A conversa de um espaço Claude SHALL usar a mesma metade do chat: abas, histórico, modos, fio, Parar, cópia e citação. A janela SHALL NOT abrir outro painel de agente nem ganhar ícone na faixa. Toda conversa de um espaço SHALL ser do provedor do espaço e SHALL NOT mudar de provedor.

#### Scenario: Espaço Claude

- **WHEN** a pessoa abre a janela de um espaço Claude e envia um prompt
- **THEN** o chat mostra a conversa nas mesmas abas e no mesmo histórico
- **THEN** o id do agente começa com `claude-`
- **THEN** a faixa tem os mesmos ícones de um espaço Cursor

#### Scenario: Dois espaços nos mesmos diretórios

- **WHEN** o espaço Cursor Loja e o espaço Claude Loja Claude têm o mesmo diretório e os dois estão abertos
- **THEN** cada janela mostra só as conversas do seu espaço
- **THEN** as conversas de Loja continuam no Cursor e as de Loja Claude no Claude

### Requirement: Modelos do espaço Claude

Num espaço Claude, o seletor de modelos SHALL listar Padrão e os modelos que a Anthropic devolve para a chave da conta do espaço, com o rótulo «Claude Agent» no topo da lista. Padrão SHALL abrir a run sem modelo nomeado. A escolha SHALL ficar em `model.json` do espaço, na chave `claude`, e uma escolha do Cursor no mesmo arquivo SHALL NOT valer na run Claude. O seletor SHALL NOT mostrar parâmetros nesta change. Sem a lista, o seletor SHALL dizer que a lista de modelos não veio e Padrão SHALL continuar.

#### Scenario: Lista Claude

- **WHEN** o espaço é Claude e a pessoa abre o seletor
- **THEN** vê «Claude Agent», Padrão e os modelos da Anthropic
- **THEN** não vê Auto, Composer nem os modelos do Cursor

#### Scenario: Escolha do Cursor copiada

- **WHEN** o `model.json` do espaço Claude tem no topo uma escolha do Cursor e não tem `claude`
- **THEN** o seletor mostra Padrão
- **THEN** a run Claude abre sem modelo nomeado

### Requirement: Limite do Cursor fora do espaço Claude

Num espaço Claude, o chat SHALL NOT mostrar o aviso de limite do período, SHALL NOT trocar para o Composer e SHALL NOT bloquear a run por esse período. Context Usage SHALL NOT mostrar número inventado para a conversa Claude.

#### Scenario: Sem aviso de limite

- **WHEN** o espaço é Claude e uma conta Cursor desta máquina tem o período esgotado
- **THEN** a run Claude abre
- **THEN** o aviso de limite não aparece

#### Scenario: Escolher modelo sem limite

- **WHEN** o espaço é Claude e a pessoa escolhe um modelo Claude
- **THEN** a escolha não passa pelo limite do período nem vira Composer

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

O menu Context Usage SHALL NOT mostrar percentual, tokens nem linhas de consumo enquanto a conversa em foco não tiver mensagem do usuário. Nesse estado o menu SHALL dizer «Sem uso ainda» e o anel SHALL ficar vazio. Com a primeira mensagem, o menu SHALL mostrar as linhas contáveis de «Context Usage só com o que se conta», com «~».

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo e aciona o anel de contexto
- **THEN** o menu diz «Sem uso ainda» e não mostra percentual, tokens nem linhas
- **THEN** o anel está vazio

#### Scenario: Primeira mensagem

- **WHEN** a conversa tem a primeira mensagem do usuário
- **THEN** o menu mostra «~Conversation» e as outras linhas que tenham fonte, todas com «~»
- **THEN** o menu não mostra System prompt, Tool definitions nem Subagents

### Requirement: Context Usage só com o que se conta

O menu Context Usage SHALL mostrar apenas linhas com fonte, todas com o rótulo precedido de «~»: Skills (a listagem `nome: resumo` que a run recebe, chars/4), Summarized conversation (o texto da última linha `summary`, chars/4) e Conversation (o texto do fio, chars/4: user, assistant, thinking, tool, plan e question, sem as linhas `status` e sem `summary`). Rules SHALL ficar fora enquanto o projeto não enviar regras ao Cursor: sem fonte, a linha SHALL NOT aparecer. System prompt, Tool definitions, Subagents e a base de MCP SHALL NOT ter constante, e uma linha com zero tokens SHALL NOT aparecer. O limite SHALL vir só do parâmetro `context` do modelo escolhido. Sem esse parâmetro, o menu SHALL mostrar «~N tokens» sem percentual e sem barra, o anel SHALL ficar vazio e SHALL NOT haver limite padrão. Com o parâmetro, o percentual SHALL ser calculado sobre esse limite. No espaço Claude o botão do Context Usage SHALL ficar oculto e SHALL NOT mostrar número. Um chat novo, sem mensagem do usuário, SHALL continuar a dizer «Sem uso ainda».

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

- **WHEN** o espaço é Claude
- **THEN** o botão do Context Usage fica oculto e nenhum número, percentual ou linha de consumo aparece

### Requirement: Context Usage com tokens reais do SDK (ponto a confirmar)

Quando `run.conversation()` ou um evento da bridge entregar `used_tokens` e `max_tokens` (`tokenDetails`), o menu Context Usage SHALL usar esse par como total e como limite, sem «~» no total, e as linhas por categoria SHALL passar a ser o detalhe. Sem esses valores, o menu SHALL seguir «Context Usage só com o que se conta», sem nenhuma mudança. Esta regra depende do SDK real (tarefas 1.6 e 6.1) e ainda não está em vigor no código: `context_usage` aceita o par `real` e o ignora, e só a maquete (`docs/design/editor.html`) o desenha. O percentual SHALL NOT sair de `TokenUsage`, que é gasto por turno e não ocupação.

#### Scenario: SDK entrega os tokens

- **WHEN** o SDK falso entrega `used_tokens` e `max_tokens` para a conversa
- **THEN** o menu mostra o total sem «~» e o percentual `used_tokens / max_tokens`
- **THEN** as linhas contáveis aparecem como detalhe

#### Scenario: SDK não entrega

- **WHEN** o SDK falso não entrega `tokenDetails`
- **THEN** o menu mostra o mesmo que em «Context Usage só com o que se conta»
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

A ação de editar SHALL ficar desabilitada com a run em curso na conversa, com o motivo visível, e o backend SHALL recusar a ação `edit` com 409 e o aviso «Pare a run antes de editar». Durante um resumo, a ação SHALL ser recusada com 409 («Aguarde o resumo antes de editar»). A ação `edit` SHALL levar o índice da linha e o texto original da linha; se o texto da linha nesse índice não bater, o backend SHALL recusar com o aviso «O fio mudou» e SHALL NOT truncar. Durante um `edit` em andamento, Parar SHALL continuar aceito.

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

### Requirement: Editar no espaço Claude usa fork_session (ponto a confirmar)

No espaço Claude, editar uma mensagem SHALL retomar a sessão com `fork_session=True`, `resume_session_at` no uuid da mensagem anterior à editada e `resume_drops_turn` no uuid do prompt editado. O uuid de cada mensagem do usuário e do assistente SHALL ser guardado na linha do fio e SHALL NOT ir ao celular nem aos logs. Esta regra depende do SDK real (tarefas 2.14 e 2.15, abertas): enquanto não for confirmada, o botão «Editar» SHALL ficar oculto no espaço Claude e o servidor SHALL recusar `edit` com 422. Só o uuid da mensagem do usuário, usado pelo Restore checkpoint, já é gravado.

#### Scenario: Fork pela mensagem anterior

- **WHEN** a pessoa edita uma mensagem numa conversa Claude e o SDK falso aceita `fork_session`
- **THEN** a retomada recebe `fork_session=True` e os uuid da mensagem anterior e do prompt editado
- **THEN** o fio fica truncado e a run recomeça com o texto editado

#### Scenario: uuid fica no servidor

- **WHEN** a run Claude grava o uuid de uma mensagem
- **THEN** a resposta ao celular e o log não trazem esse uuid

### Requirement: Resumir a conversa local

O compositor SHALL reconhecer `/summarize` e `/compact` (Enter), e o menu `/` SHALL ter o item «Summarize», que só insere o chip (o Enter executa; `/compact` vale só digitado) e SHALL chamar `summarize()` do agente local sem enviar mensagem. Enquanto resume, o fio SHALL mostrar «Resumindo…». O resultado SHALL entrar no fio como uma linha `summary` com o texto-resumo, desenhada como o bloco recolhível «Resumo da conversa» com o tamanho em tokens, e a linha «Summarized conversation» do Context Usage SHALL passar a ter o tamanho desse texto. A linha `summary` SHALL NOT ir ao celular. Com a run em curso na conversa, o pedido SHALL ser recusado com «Pare a run antes de resumir.». Numa conversa sem mensagens, resumir SHALL NOT fazer nada e SHALL NOT abrir run.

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

No espaço Claude, as runs SHALL abrir com `enable_file_checkpointing=True` e `extra_args={"replay-user-messages": None}`, e o uuid do eco do prompt SHALL ser gravado na linha `user` do turno. A mensagem do usuário SHALL ter a ação «Restore checkpoint», que SHALL chamar `rewind_files` com o uuid dessa mensagem pela ação `restoreCheckpoint {line, text}`. A linha SHALL ser achada pelo índice e pelo texto: se não baterem, a ação SHALL ser recusada com 409 «O fio mudou». Antes de enviar, o clique SHALL abrir uma confirmação no lugar do balão («Restaurar os arquivos ao ponto desta mensagem? O que mudou depois dela será sobrescrito.», com Restaurar e Cancelar; Esc cancela), porque a restauração sobrescreve arquivos. O botão SHALL mostrar «Restaurando…» enquanto a ação corre. A restauração SHALL NOT cortar o fio: ao fim entra só a nota «Arquivos restaurados ao ponto desta mensagem.», gravada com a conversa e fora do celular. A ação SHALL ser recusada com 409 com a run em curso («Pare a run antes de restaurar») e na linha sem uuid («Esta mensagem não tem checkpoint»), e o botão SHALL ficar desabilitado com esses motivos. Falha do SDK SHALL avisar e SHALL NOT mudar o fio. O uuid SHALL NOT ir ao HTML (a linha só leva `data-checkpoint="1"`) nem ao celular. O `rewind_files` e o `replay-user-messages` com o SDK real são ponto a confirmar (tarefa 4.8).

#### Scenario: Restaurar

- **WHEN** a conversa Claude está parada e a pessoa aciona «Restore checkpoint» numa mensagem do usuário e confirma
- **THEN** o SDK falso recebe `rewind_files` com o uuid dessa mensagem
- **THEN** a run abriu com o checkpoint de arquivos habilitado
- **THEN** o fio mantém todas as mensagens e ganha «Arquivos restaurados ao ponto desta mensagem.»

#### Scenario: Cancelar a confirmação

- **WHEN** a confirmação está aberta e a pessoa aciona Cancelar ou Esc
- **THEN** nada é enviado e `rewind_files` não é chamado

#### Scenario: Run em curso

- **WHEN** a run Claude está em curso e a ação chega ao backend
- **THEN** a resposta é 409 com «Pare a run antes de restaurar» e `rewind_files` não é chamado

#### Scenario: Mensagem sem checkpoint

- **WHEN** a linha da mensagem não tem uuid
- **THEN** o botão está desabilitado com «Esta mensagem não tem checkpoint»
- **THEN** a ação é recusada com 409 e `rewind_files` não é chamado

### Requirement: Checkpoint indisponível no Cursor

No espaço Cursor, «Restore checkpoint» SHALL ficar desabilitado com o motivo «O SDK não oferece checkpoint», e o backend SHALL NOT chamar o SDK por essa ação.

#### Scenario: Espaço Cursor

- **WHEN** o espaço é Cursor e a pessoa abre as ações de uma mensagem do usuário
- **THEN** «Restore checkpoint» aparece desabilitado com o motivo «O SDK não oferece checkpoint»
- **WHEN** a ação `restoreCheckpoint` chega ao backend
- **THEN** a resposta é 409 com esse motivo e o SDK não é chamado

### Requirement: Payload só com o que mudou

O documento de topo da tela SHALL trazer só os campos de topo cuja assinatura mudou desde o `rev` que o cliente informou (candidatos: `models`, `modes`, `slash`, `search`, `tabs`, `history`, `steps`, `contextUsage`, `placeholder`, `emptyText`, `modelsLabel`). Os campos voláteis (`working`, `header`, `sendLabel`, `asking`, `error`, `runError`, `notice`, `refused`, `focused`, `rev`) SHALL ir sempre. Na tela, campo ausente SHALL significar «igual ao anterior»; se faltar um campo sem valor guardado, a extensão SHALL pedir o documento inteiro no ciclo seguinte. Trocar de agente, de conta ou de pasta SHALL contar como mudança de todos os campos. Um cliente sem `rev`, ou com `rev` de outra época ou de outro agente, SHALL receber todos os campos.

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
