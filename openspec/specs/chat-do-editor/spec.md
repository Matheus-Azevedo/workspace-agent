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

Cada conversa SHALL nascer com a pasta escolhida e a conta em uso. Trocar a pasta SHALL trocar as abas abertas e o histórico pelos dessa pasta. Trocar a conta SHALL trocar as abas e o histórico pelos dessa conta, dentro da pasta aberta, e SHALL NOT sair da outra conta. Uma conversa SHALL NOT mudar de pasta nem de conta. A conversa anterior SHALL voltar quando a pasta e a conta dela forem escolhidas de novo. Um chat novo SHALL nascer na pasta escolhida e na conta em uso. Sair de uma conta SHALL tirá-la da lista e SHALL deixar as conversas, os servidores MCP e o perfil `browser/<id>/` no disco, no mesmo id, como em `configuracoes-do-editor`. A mesma conta que entra de novo SHALL achar essas conversas. Relogar SHALL NOT apagá-las. Apagar SHALL removê-las.

#### Scenario: Troca de pasta

- **WHEN** a pessoa escolhe outra pasta
- **THEN** as abas e o histórico passam a ser os dessa pasta
- **THEN** as conversas da pasta anterior continuam guardadas

#### Scenario: Troca de conta

- **WHEN** a pessoa clica numa conta que não está em uso
- **THEN** as abas e o histórico passam a ser os dessa conta na pasta aberta
- **THEN** a outra conta continua ligada

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo
- **THEN** esse chat é da pasta escolhida e da conta em uso

#### Scenario: Sair deixa os fios salvos

- **WHEN** a pessoa sai da conta pessoal
- **THEN** essa conta sai da lista
- **THEN** as conversas, os servidores e o perfil dela continuam no disco
- **THEN** as conversas, os servidores e o perfil da outra conta continuam
- **WHEN** a mesma conta entra de novo
- **THEN** as conversas dela voltam

### Requirement: Histórico e permanência

O histórico SHALL listar as conversas salvas, inclusive aba já fechada, e SHALL reabrir o fio. Fechar a janela SHALL guardar as conversas em `conversations.json`, na raiz do diretório desta cópia definido em `janela-do-editor`. Cada conversa SHALL trazer o id do agente, a pasta, a conta e o fio. Esse arquivo SHALL NOT trazer a chave, o segredo nem o token. O arquivo aberto SHALL voltar pelo workbench, em `editor/`, e SHALL NOT ser copiado nesse JSON. As conversas criadas neste editor SHALL ser as que o celular lista, continua e para em Diretório local. O celular SHALL recebê-las pela API e SHALL NOT abrir o arquivo. O chat já aberto no editor do Cursor SHALL NOT entrar nessa lista. Quando o processo encerra e sobe de novo, a continuação SHALL usar o mesmo agente já salvo, lido desse arquivo, e SHALL NOT abrir um agente novo com o texto antigo colado. A lista do celular SHALL ser a dessas conversas salvas.

#### Scenario: Aba fechada

- **WHEN** a pessoa escolhe no histórico uma conversa cuja aba foi fechada
- **THEN** a aba volta com o fio que já tinha

#### Scenario: Processo sobe de novo

- **WHEN** a conversa foi salva, o processo encerrou, subiu de novo e o celular manda outra mensagem nesse agente
- **THEN** o id do agente é o mesmo, lido de `conversations.json`
- **THEN** o celular vê essa conversa na mesma lista do editor

#### Scenario: Conversa sem segredo

- **WHEN** a janela fecha com uma conversa salva
- **THEN** `conversations.json` tem o id do agente, a pasta, a conta e o fio
- **THEN** a chave não está nesse arquivo
