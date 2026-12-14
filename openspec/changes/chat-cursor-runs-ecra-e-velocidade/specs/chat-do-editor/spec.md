## ADDED Requirements

### Requirement: Segunda aba com outra run em curso

Com uma conversa a trabalhar, a pessoa SHALL poder mudar para outra aba (ou criar Novo chat) e enviar. Esse envio SHALL abrir outro agente e outra run (201). Cada aba em curso SHALL mostrar o próprio «Trabalhando». Trocar de aba SHALL mostrar o fio daquela conversa, sem misturar linhas.

#### Scenario: Envio na aba nova enquanto outra trabalha

- **WHEN** uma conversa tem run `running` e a pessoa envia noutra aba parada
- **THEN** o envio SHALL criar a run nova com 201
- **AND** as duas abas SHALL mostrar o próprio estado de trabalho

### Requirement: Slash da conversa em foco

O menu slash SHALL abrir no compositor da conversa em foco segundo o estado dessa conversa. O sinal «agente a trabalhar» usado para o menu SHALL ser o da conversa em foco, não um sinal global de qualquer run. O menu SHALL poder abrir no compositor de uma conversa parada mesmo com outra conversa a trabalhar.

#### Scenario: Slash na aba parada com outra run

- **WHEN** outra conversa está `running` e a pessoa está na aba de uma conversa parada e digita `/`
- **THEN** o menu slash SHALL abrir nessa aba

### Requirement: Chip de comando slash como no Cursor

O comando chamado no chat (`/nome`) SHALL aparecer como o chip do Cursor: fundo amarelo secundário, texto amarelo primário, `border-radius: 6px`, `padding: 1px 4px`, `cursor: pointer`. SHALL valer na bolha já enviada e, se o Cursor pintar no compositor, no compositor desta cópia. O app SHALL NOT usar a cor de link para o comando. Cursor Dark, Cursor Light e o tema padrão desta cópia SHALL usar os valores do Cursor correspondente. A tela construída SHALL ficar igual a `docs/design/editor.html`.

#### Scenario: Comando na bolha do utilizador

- **WHEN** a pessoa enviou uma mensagem com `/comando` no texto
- **THEN** o comando SHALL estar marcado com o chip amarelo (não com a cor de link)

### Requirement: Links do fio como no Cursor

Os links do markdown da resposta e os links que a pessoa vê no chat SHALL usar a cor `textLink` do Cursor do tema activo, sem sublinhado em repouso, e no hover a cor activa com sublinhado. Cursor Dark: `#8FBFFF`. Cursor Light: `#085AB2`. O tema padrão desta cópia SHALL seguir o Dark correspondente. A tela construída SHALL ficar igual a `docs/design/editor.html`.

#### Scenario: Link em repouso e no hover

- **WHEN** há um link no fio do chat
- **THEN** em repouso SHALL ter a cor de link do tema e SHALL NOT ter sublinhado
- **AND** no hover SHALL ter a cor activa e sublinhado

## MODIFIED Requirements

### Requirement: Uma conversa, um fio

Cada aba continua com o próprio fio. Com várias runs ao mesmo tempo, cada aba em curso SHALL mostrar só as linhas daquela conversa. Parar na aba em foco SHALL cancelar só essa run.

#### Scenario: Parar não mistura nem para a outra

- **WHEN** há duas conversas a trabalhar e a pessoa pede Parar na aba em foco
- **THEN** só essa conversa SHALL deixar de trabalhar
- **AND** o fio da outra aba SHALL continuar a actualizar-se
