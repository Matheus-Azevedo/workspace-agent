## ADDED Requirements

### Requirement: Botão Conversas na aba do Claude

No espaço com a extensão do Claude, a aba do Claude SHALL ter o botão Conversas. Ele SHALL abrir uma lista das conversas do espaço, da mais nova para a mais antiga, com título, hora e estado, separada por dia. A lista SHALL ser relida a cada abertura e em Atualizar, sem fechar. Escolher SHALL abrir a conversa pelo comando da extensão, sem alterar a extensão.

#### Scenario: Conversa nova do celular

- **WHEN** a lista está aberta, o celular começa uma conversa e a pessoa clica em Atualizar
- **THEN** a conversa aparece na lista, que continua aberta com a mesma linha marcada

#### Scenario: Conversa já aberta

- **WHEN** a pessoa escolhe uma conversa que já tem aba
- **THEN** a janela vai para a aba dela e não abre outra

#### Scenario: Em uso no celular

- **WHEN** a pessoa escolhe uma conversa em que o celular está trabalhando
- **THEN** a janela avisa que o resto não aparece ao vivo e só abre em «Abrir assim mesmo»

#### Scenario: Janela sem a ligação com o celular

- **WHEN** a pessoa escolhe uma conversa começada no celular numa janela aberta sem «Claude pelo celular»
- **THEN** a janela diz para ligar a função e reabrir o espaço, e não abre uma aba vazia

#### Scenario: Lista vazia ou sem resposta

- **WHEN** não há conversas, ou o computador não responde
- **THEN** a lista diz o motivo e continua com Atualizar
