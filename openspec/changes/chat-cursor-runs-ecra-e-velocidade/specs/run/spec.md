## ADDED Requirements

### Requirement: Ambiente de sessão nos MCP stdio da run

A run SHALL entregar a cada MCP stdio o ambiente da sessão gráfica do processo da app: `DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS` e `PATH`, quando esses nomes existirem no processo. O `env` gravado no servidor SHALL continuar valendo e SHALL sobrescrever só as chaves que ele define. O app SHALL NOT gravar essas variáveis de sessão em `mcp.json`. O app SHALL NOT mostrar comando, env nem segredo na tela nem no log. `probe_stdio` e a config que a run manda ao SDK SHALL ver o mesmo ambiente de sessão efectivo.

#### Scenario: Stdio sem env próprio recebe a sessão

- **WHEN** o processo tem `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0` e `XAUTHORITY` definidos e a run monta a config de um servidor stdio sem `env` próprio
- **THEN** a config enviada ao SDK SHALL incluir esses nomes com os mesmos valores

#### Scenario: Env gravado sobrescreve só a chave definida

- **WHEN** o processo tem `DISPLAY` e `WAYLAND_DISPLAY` e o servidor tem `env` com `DISPLAY` próprio
- **THEN** a config SHALL usar o `DISPLAY` do servidor e SHALL NOT apagar `WAYLAND_DISPLAY` da sessão

#### Scenario: chrome-devtools abre o browser da sessão

- **WHEN** a pessoa, com a janela desta cópia aberta nesta sessão gráfica, inicia uma run que chama `chrome-devtools` `list_pages` ou `new_page`
- **THEN** o Edge de `/usr/bin/microsoft-edge` SHALL abrir e a ferramenta SHALL NOT responder «Missing X server»
- **AND** o filho `chrome-devtools-mcp` SHALL ter `DISPLAY`, `WAYLAND_DISPLAY` e `XAUTHORITY` no ambiente

### Requirement: Várias runs ao mesmo tempo

Com uma run em curso numa conversa, a pessoa SHALL poder abrir outra aba e enviar. Esse envio SHALL abrir outro agente e outra run. A resposta SHALL ser 201. A run anterior SHALL continuar. `POST /runs` de qualquer cliente enquanto outra run está `running` SHALL abrir o agente novo e SHALL NOT responder 409 por já existir uma run. Se a conta ou o SDK recusar de facto uma segunda run, a tela SHALL mostrar essa recusa. O app SHALL NOT inventar um teto baixo de runs.

#### Scenario: Segunda run enquanto outra trabalha

- **WHEN** existe uma run `running` e o cliente cria outra run noutra conversa (ou via `POST /runs`)
- **THEN** a resposta SHALL ser 201 com o agente novo
- **AND** a run anterior SHALL continuar `running`

#### Scenario: Steer na conversa em curso

- **WHEN** a conversa em foco tem run `running` e a pessoa envia outra mensagem nessa conversa
- **THEN** o envio SHALL chamar `steer` dessa run e SHALL NOT abrir outro agente

#### Scenario: Steer recusado não abre outro agente

- **WHEN** o `steer` é recusado
- **THEN** a resposta SHALL dizer que a mensagem não entrou
- **AND** o app SHALL NOT abrir outro agente

#### Scenario: Parar só a conversa em foco

- **WHEN** há duas runs `running` e a pessoa pede Parar na conversa em foco
- **THEN** só essa run SHALL ser cancelada
- **AND** a outra SHALL continuar

### Requirement: Cliente da porta por agente

Cada conta e cada pasta SHALL continuar com o cliente certo. Com duas runs ao mesmo tempo, `open`, `send`, `resume`, `steer`, `pull` e `cancel` de um agente SHALL usar o cliente desse agente (conta e pasta desse agente), não o da última pasta aberta.

#### Scenario: Duas pastas em paralelo

- **WHEN** duas runs de pastas ou contas diferentes estão abertas ao mesmo tempo
- **THEN** cada operação de um agente SHALL usar o cliente do slot desse agente

## REMOVED Requirements

### Requirement: Run ocupada

**Reason:** O produto passa a aceitar várias runs ao mesmo tempo, como o Cursor. O 409 «Já existe uma run.» deixa de valer.

**Migration:** Remover a checagem `board.any_running()` em `create` e o 409 equivalente no fallback de steer. Actualizar testes que exigiam 409 para exigir 201 e dois agentes. A change `claude-na-run` deixa de impor uma run por vez frente a esta.
