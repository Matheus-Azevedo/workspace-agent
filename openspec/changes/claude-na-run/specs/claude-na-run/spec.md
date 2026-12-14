## ADDED Requirements

### Requirement: Run Claude na pasta cadastrada

Com uma conta Claude em uso, abrir uma run SHALL criar uma sessão do `claude-agent-sdk` por `ClaudeSDKClient`, com `cwd` na pasta cadastrada escolhida, ou no checkout da worktree quando houver. O id do agente SHALL começar com `claude-`. A run SHALL NOT abrir o `cursor-sdk`. Pasta fora da lista SHALL ser recusada como hoje.

#### Scenario: Abrir na pasta

- **WHEN** a conta em uso é Claude e o chat envia um prompt na pasta `loja-api`
- **THEN** o adaptador Claude recebe `cwd` igual ao caminho de `loja-api`
- **THEN** o id do agente começa com `claude-`
- **THEN** o adaptador do Cursor não é chamado

#### Scenario: Conta Cursor segue no Cursor

- **WHEN** a conta em uso é Cursor e o chat envia um prompt
- **THEN** o adaptador do Cursor abre a run como hoje
- **THEN** o adaptador Claude não é chamado

### Requirement: Chave só no subprocesso

A chave da conta Claude SHALL entrar só no ambiente do subprocesso do agente, por `ClaudeAgentOptions.env`, em `ANTHROPIC_API_KEY`. O ambiente do processo Python SHALL NOT ganhar `ANTHROPIC_API_KEY`. O mesmo `env` SHALL deixar vazios `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX` e `CLAUDE_CODE_USE_FOUNDRY`. A chave Claude SHALL NOT ir para `api.cursor.com`, para o celular, para Logs, para `conversations.json` nem para a resposta da API. A chave Admin da conta SHALL NOT entrar no `env` da sessão nem em `os.environ`.

#### Scenario: Chave no env da sessão

- **WHEN** a run Claude abre com a chave da conta
- **THEN** as opções da sessão trazem essa chave em `env["ANTHROPIC_API_KEY"]`
- **THEN** `os.environ` não tem `ANTHROPIC_API_KEY` depois da abertura

#### Scenario: Chave Admin fora da run

- **WHEN** a run Claude abre numa conta com chave Admin gravada
- **THEN** as opções da sessão não trazem a chave Admin em nenhum campo de `env`
- **THEN** `os.environ` não tem a chave Admin

#### Scenario: Cursor não recebe a chave Claude

- **WHEN** a conta em uso é Claude e a janela pede a lista de modelos ou o consumo
- **THEN** nenhum pedido a `api.cursor.com` leva a chave Claude

#### Scenario: Log sem a chave

- **WHEN** a run Claude abre, termina ou falha
- **THEN** a aba Logs não contém a chave
- **THEN** `conversations.json` não contém a chave

### Requirement: Configuração isolada

A sessão SHALL usar `CLAUDE_CONFIG_DIR` em `claude/<id da conta>/`, na raiz do diretório desta cópia, com modo `0700`, e `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`. A sessão SHALL NOT ler `~/.claude` nem usar o login do claude.ai que houver nesta máquina. `setting_sources` SHALL ser só `project`.

#### Scenario: Diretório da conta

- **WHEN** a run Claude da conta `pessoal` abre
- **THEN** `env["CLAUDE_CONFIG_DIR"]` aponta para `claude/pessoal/` dentro do diretório desta cópia
- **THEN** esse diretório existe com modo `0700`
- **THEN** `setting_sources` é `["project"]`
- **THEN** `env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"]` é `1`

### Requirement: Import só na run Claude

O processo SHALL importar `claude_agent_sdk` só ao abrir ou retomar uma run Claude. Subir o processo e rodar uma run do Cursor SHALL NOT importar esse pacote.

#### Scenario: Run do Cursor sem import

- **WHEN** o processo sobe e roda uma run com conta Cursor
- **THEN** `claude_agent_sdk` não está em `sys.modules`

### Requirement: Mensagens no fio

As mensagens do SDK SHALL virar as mesmas linhas do fio que o chat já desenha. Texto e pensamento em pedaços SHALL entrar na hora e SHALL NOT repetir quando a mensagem completa chegar. `TodoWrite` SHALL virar a lista de tarefas. `ExitPlanMode` SHALL virar o cartão do plano. As outras ferramentas SHALL virar linha de ferramenta com nome e alvo. O resultado da ferramenta SHALL mudar o estado dessa linha para concluída ou erro. O fim SHALL virar o estado `finished` ou `error`. Custo e uso SHALL NOT entrar no fio.

#### Scenario: Texto em pedaços

- **WHEN** chegam dois pedaços de texto e depois a mensagem completa com o mesmo texto
- **THEN** o fio mostra o texto uma vez

#### Scenario: Ferramenta com resultado

- **WHEN** chega o uso de `Read` com `file_path` `src/app.py` e depois o resultado sem erro
- **THEN** o fio mostra a linha de ferramenta `Read` com o alvo `src/app.py`
- **THEN** essa linha termina concluída

#### Scenario: Ferramenta com erro

- **WHEN** o resultado de uma ferramenta chega com `is_error`
- **THEN** a linha dessa ferramenta fica em erro

#### Scenario: Plano e tarefas

- **WHEN** chega `TodoWrite` com duas tarefas e depois `ExitPlanMode` com um plano
- **THEN** o fio mostra a lista com as duas tarefas e o cartão do plano

#### Scenario: Fim com erro

- **WHEN** o `ResultMessage` chega com `is_error`
- **THEN** o estado da run é `error`

### Requirement: Custo do fim da resposta

Ao chegar o `ResultMessage`, a porta Claude SHALL entregar `total_cost_usd` e `usage` ao retorno de gasto, com a conta da run. Se o valor for acumulado da sessão, a porta SHALL entregar só a diferença desde a resposta anterior. Custo e uso SHALL NOT entrar no fio nem na API do celular.

#### Scenario: Gasto entregue

- **WHEN** o `ResultMessage` chega com `total_cost_usd` 0,10 e 1000 tokens de entrada
- **THEN** o retorno de gasto recebe a conta, 0,10 e os tokens
- **THEN** o fio não tem custo nem tokens

#### Scenario: Parar sem resultado

- **WHEN** Parar encerra a resposta e nenhum `ResultMessage` chega
- **THEN** nada é somado
- **THEN** o estado da run é `cancelled`

### Requirement: Pergunta segura a run

Quando o Claude chamar `AskUserQuestion`, a pergunta e as opções SHALL aparecer no chat como a pergunta com alternativas que já existe, e a run SHALL esperar. A escolha SHALL voltar à mesma sessão como resposta dessa ferramenta. Pular SHALL negar a ferramenta sem interromper a run.

#### Scenario: Escolher uma opção

- **WHEN** o Claude pergunta «Qual banco?» com as opções Postgres e SQLite e a pessoa escolhe SQLite
- **THEN** o chat mostrou a pergunta com as duas opções
- **THEN** a ferramenta volta com a resposta SQLite para «Qual banco?»

#### Scenario: Pular

- **WHEN** a pessoa pula a pergunta
- **THEN** a ferramenta é negada
- **THEN** a run continua

### Requirement: Direcionar, continuar e Parar

Com a run Claude em curso, enviar SHALL mandar o texto para a mesma sessão. Se o SDK recusar, a resposta SHALL dizer que a mensagem não entrou e SHALL NOT abrir outra sessão. Com a run parada, enviar SHALL continuar a mesma sessão com outro id de run. Parar SHALL chamar `interrupt` e SHALL deixar a run em `cancelled`.

#### Scenario: Direcionar

- **WHEN** a run Claude está em `running` e a mesma conversa envia outro texto
- **THEN** o texto vai para a mesma sessão
- **THEN** outro agente não é aberto

#### Scenario: Continuar

- **WHEN** a run Claude terminou e a mesma conversa envia outro texto
- **THEN** o id do agente é o mesmo e o id da run é outro

#### Scenario: Parar

- **WHEN** a pessoa aciona Parar com a run Claude em curso
- **THEN** o adaptador chama `interrupt`
- **THEN** o estado da run é `cancelled`

### Requirement: Retomar depois de subir de novo

Depois que o processo encerra e sobe de novo, a continuação de uma conversa Claude SHALL abrir a sessão com `resume` igual ao id gravado e o mesmo `cwd`. SHALL NOT colar o fio antigo no prompt. Sessão que não existe mais SHALL responder que o agente salvo não foi encontrado.

#### Scenario: Retomar

- **WHEN** `conversations.json` tem a conversa `claude-<uuid>` e a pessoa envia texto nela depois de subir de novo
- **THEN** o adaptador Claude abre com `resume` igual a esse uuid
- **THEN** o prompt enviado é só o texto novo

#### Scenario: Sessão perdida

- **WHEN** a sessão gravada não existe mais
- **THEN** a resposta é 404 e diz que o agente salvo não foi encontrado

### Requirement: Falha do Claude Agent

Sem o binário do Claude Code, a run SHALL responder 502 «A run não começou.» e Logs SHALL dizer que o Claude Agent não foi encontrado nesta máquina. Falha do subprocesso SHALL deixar a run em `error`. O `stderr` do subprocesso SHALL NOT entrar em Logs.

#### Scenario: Binário ausente

- **WHEN** o SDK falso levanta `CLINotFoundError` na abertura
- **THEN** a resposta é 502
- **THEN** Logs diz que o Claude Agent não foi encontrado nesta máquina

#### Scenario: Subprocesso falha

- **WHEN** o SDK falso levanta `ProcessError` com `stderr` durante a run
- **THEN** a run fica em `error`
- **THEN** Logs não contém esse `stderr`

### Requirement: Sem login do claude.ai

O produto SHALL autenticar o Claude só pela chave da API. A janela SHALL NOT oferecer login do claude.ai, OAuth da assinatura nem o painel da extensão Claude Code. A tela SHALL NOT chamar o provedor de «Claude Code».

#### Scenario: Aba Conta

- **WHEN** a pessoa adiciona uma conta Claude
- **THEN** o formulário pede nome e chave da API
- **THEN** não há botão de entrar com o claude.ai
- **THEN** o texto «Claude Code» não aparece

### Requirement: Prompt do Claude Code

A sessão SHALL abrir com o prompt de sistema `claude_code` do SDK, e o texto que o workspace acrescenta SHALL ir em `append`. A sessão SHALL NOT abrir com o prompt mínimo do SDK.

#### Scenario: Preset na abertura

- **WHEN** a run Claude abre
- **THEN** `system_prompt` é o preset `claude_code`

### Requirement: Servidores MCP da conta na run Claude

A run Claude SHALL receber os servidores ligados da conta Claude em uso, inclusive os de plugin ligado, no formato de `mcp_servers.run_config`, junto com o servidor interno `workspace`. As ferramentas desses servidores e as de `workspace` SHALL estar em `allowed_tools`. `AskUserQuestion` SHALL NOT estar em `allowed_tools`. Servidor desligado, de plugin desligado ou de outra conta SHALL NOT entrar. A linha de ferramenta MCP SHALL mostrar o nome do servidor como está na aba.

#### Scenario: Servidor ligado

- **WHEN** a conta Claude tem `github` ligado e `postgres` desligado e a run abre
- **THEN** `mcp_servers` tem `workspace` e `github`, sem `postgres`
- **THEN** `allowed_tools` tem `mcp__workspace__*` e `mcp__github__*`

#### Scenario: Servidor da outra conta

- **WHEN** a conta Cursor tem `jira` ligado e a run Claude abre
- **THEN** `jira` não está em `mcp_servers`

#### Scenario: Linha do servidor

- **WHEN** chega o uso de `mcp__meu_servidor__buscar` e o servidor na aba se chama `meu.servidor`
- **THEN** a linha mostra a ferramenta `buscar` e o servidor `meu.servidor`

### Requirement: Regras do Cursor na run Claude

Com o interruptor ligado, a run Claude SHALL receber as regras da pasta em `.cursor/rules` e o `.cursorrules` da raiz, sem escrever arquivo na pasta. Regra com `alwaysApply: true` e o `.cursorrules` SHALL entrar no `append` do prompt. Regra com `globs` ou só com `description` SHALL ser listada na ferramenta `read_rule`, com os globs ou a descrição, e SHALL ser lida por ela. Regra sem nenhum desses campos SHALL NOT entrar. Quando a pasta tem `AGENTS.md` e também `CLAUDE.md`, o `AGENTS.md` SHALL entrar no `append`. Sem `CLAUDE.md`, a ponte SHALL NOT repetir o `AGENTS.md`. O texto da regra SHALL NOT entrar em Logs. Com o interruptor desligado, nenhuma regra do Cursor SHALL entrar.

#### Scenario: Regra sempre aplicada

- **WHEN** a pasta tem `.cursor/rules/estilo.mdc` com `alwaysApply: true`
- **THEN** o `append` do prompt traz o texto de `estilo.mdc`
- **THEN** nenhum arquivo novo aparece na pasta

#### Scenario: Regra por glob

- **WHEN** a pasta tem `.cursor/rules/api.mdc` com `globs: src/api/**`
- **THEN** a descrição de `read_rule` lista `api` com `src/api/**`
- **THEN** `read_rule("api")` devolve o texto da regra

#### Scenario: AGENTS.md com CLAUDE.md

- **WHEN** a pasta tem `AGENTS.md` e `CLAUDE.md`
- **THEN** o `append` traz o texto de `AGENTS.md`

#### Scenario: AGENTS.md sozinho

- **WHEN** a pasta tem `AGENTS.md` e não tem `CLAUDE.md`
- **THEN** o `append` não traz `AGENTS.md`

#### Scenario: Regra manual

- **WHEN** a pasta tem uma regra sem `alwaysApply`, `globs` e `description`
- **THEN** ela não está no `append` nem em `read_rule`

### Requirement: Plano espera Construir

No modo Plan, a run Claude SHALL negar `ExitPlanMode` sem interromper, SHALL mostrar o cartão do plano e SHALL terminar sem editar arquivo. Construir SHALL passar a sessão para `acceptEdits` antes de enviar «Construa o plano.».

#### Scenario: Plano pronto

- **WHEN** a conversa está em Plan e o Claude chama `ExitPlanMode` com um plano
- **THEN** a ferramenta é negada
- **THEN** o fio mostra o cartão do plano com Construir
- **THEN** nenhum arquivo da pasta mudou

#### Scenario: Construir

- **WHEN** a pessoa aciona Construir
- **THEN** o adaptador chama `set_permission_mode("acceptEdits")` e depois envia «Construa o plano.» na mesma sessão

### Requirement: Modo e modelo seguem a conversa

Antes de cada envio numa sessão Claude viva, o adaptador SHALL aplicar o modo e o modelo atuais da conversa: `set_permission_mode` quando o modo mudou e `set_model` quando o modelo mudou, com `None` para Padrão. Sem mudança, o adaptador SHALL NOT chamar essas funções.

#### Scenario: Trocar para Plan

- **WHEN** a conversa estava em Agente, a pessoa escolhe Plan e envia
- **THEN** o adaptador chama `set_permission_mode("plan")` antes do envio

#### Scenario: Trocar de modelo

- **WHEN** a pessoa escolhe outro modelo Claude na conversa aberta e envia
- **THEN** o adaptador chama `set_model` com esse id antes do envio

### Requirement: Clientes vivos

O adaptador SHALL manter conectados só o cliente da run em curso e o da conversa em foco. Trocar o foco, ou terminar uma run fora de foco, SHALL desconectar o cliente dessa conversa. A próxima mensagem nela SHALL usar `resume`.

#### Scenario: Troca de aba

- **WHEN** a conversa A está parada, a pessoa passa para a aba B e envia nela
- **THEN** o cliente de A é desconectado
- **WHEN** a pessoa volta para A e envia
- **THEN** o adaptador abre A com `resume`

### Requirement: Comandos da conta Claude

Com conta Claude em uso, o menu `/` SHALL listar também `.claude/commands` da pasta e `~/.claude/commands`, e o workspace SHALL expandir esses comandos como expande os de `.cursor/commands`. Com o mesmo nome, a pasta SHALL vencer a máquina e `.claude` SHALL vencer `.cursor`. Com conta Cursor, o menu SHALL continuar como hoje.

#### Scenario: Comando da pasta

- **WHEN** a conta em uso é Claude e a pasta tem `.claude/commands/revisar.md`
- **THEN** o menu `/` lista `revisar`
- **THEN** enviar `/revisar` manda o texto do arquivo para a run
