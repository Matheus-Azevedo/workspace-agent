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

O histórico SHALL listar as conversas do espaço, inclusive aba já fechada, e SHALL reabrir o fio. Cada mudança do fio SHALL gravar `espacos/<id>/conversations.json`, no máximo uma vez por segundo, no fim de cada run e ao fechar, com troca atômica do arquivo. Cada conversa SHALL trazer o id do agente, o espaço, o `cwd` e os `dirs` em que nasceu, a conta e o fio. Esse arquivo SHALL NOT trazer a chave, o segredo, a credencial interna nem o token. O arquivo aberto SHALL voltar pelo workbench e SHALL NOT ser copiado nesse JSON. As conversas criadas neste editor SHALL ser as que o celular lista, continua e para em Diretório local, pelo guia. O celular SHALL NOT abrir o arquivo. O chat já aberto no editor do Cursor SHALL NOT entrar nessa lista. Quando o runtime encerra e sobe de novo, a continuação SHALL usar o mesmo agente já salvo, no `cwd` em que nasceu, e SHALL NOT abrir um agente novo com o texto antigo colado.

#### Scenario: Aba fechada

- **WHEN** a pessoa escolhe no histórico uma conversa cuja aba foi fechada
- **THEN** a aba volta com o fio que já tinha

#### Scenario: Queda do processo

- **WHEN** a run escreveu um texto e o runtime cai sem fechar a janela
- **THEN** `conversations.json` do espaço já tem esse texto

#### Scenario: Processo sobe de novo

- **WHEN** a conversa foi salva, o runtime encerrou, subiu de novo e o celular manda outra mensagem nesse agente
- **THEN** o id do agente é o mesmo, lido de `conversations.json` do espaço
- **THEN** a run retoma no `cwd` em que a conversa nasceu

#### Scenario: Conversa sem segredo

- **WHEN** o fio é gravado
- **THEN** `conversations.json` tem o id do agente, o espaço, a conta e o fio
- **THEN** a chave e a credencial interna não estão nesse arquivo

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

O menu Context Usage SHALL NOT mostrar percentual, tokens nem linhas de consumo enquanto a conversa em foco não tiver mensagem do usuário. Nesse estado o menu SHALL dizer «Sem uso ainda» e o anel SHALL ficar vazio. Com a primeira mensagem, o menu SHALL mostrar a estimativa de sempre.

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo e aciona o anel de contexto
- **THEN** o menu diz «Sem uso ainda» e não mostra percentual, tokens nem linhas
- **THEN** o anel está vazio

#### Scenario: Primeira mensagem

- **WHEN** a conversa tem a primeira mensagem do usuário
- **THEN** o menu mostra o uso estimado do fio, com as linhas de sempre
