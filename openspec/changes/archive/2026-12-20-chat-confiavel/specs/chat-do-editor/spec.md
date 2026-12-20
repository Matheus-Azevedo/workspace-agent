## ADDED Requirements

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
