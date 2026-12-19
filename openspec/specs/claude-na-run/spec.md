# claude-na-run

## Purpose

Colocar o Claude no mesmo runtime da run local: o espaço com conta Claude abre o `claude-agent-sdk` nos seus diretórios, e chat, abas, histórico, Parar, continuação e API do celular seguem os mesmos.

## Requirements

### Requirement: Run Claude nos diretórios do espaço

Num espaço Claude, abrir uma run SHALL criar uma sessão do `claude-agent-sdk` por `ClaudeSDKClient`, com `cwd` na raiz principal do espaço, ou no checkout da worktree quando houver, e com os outros diretórios do espaço em `add_dirs`. A conversa SHALL gravar o `cwd` e os diretórios com que nasceu. O id do agente SHALL começar com `claude-`. A run SHALL NOT abrir o `cursor-sdk`.

#### Scenario: Abrir no espaço

- **WHEN** o espaço Claude Pesquisa tem `loja-api` como raiz principal e `loja-web` como segundo diretório, e o chat envia um prompt
- **THEN** o adaptador Claude recebe `cwd` igual ao caminho de `loja-api` e `add_dirs` com o caminho de `loja-web`
- **THEN** o id do agente começa com `claude-`

#### Scenario: Espaço Cursor segue no Cursor

- **WHEN** o espaço é Cursor e o chat envia um prompt
- **THEN** o adaptador do Cursor abre a run como na `espacos`
- **THEN** o adaptador Claude não existe nesse runtime

### Requirement: Chave só no subprocesso

A chave da conta Claude do espaço SHALL entrar só no ambiente do subprocesso do agente, por `ClaudeAgentOptions.env`, em `ANTHROPIC_API_KEY`. O ambiente do processo Python SHALL NOT ganhar `ANTHROPIC_API_KEY`. O mesmo `env` SHALL deixar vazios `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX` e `CLAUDE_CODE_USE_FOUNDRY`. A chave Claude SHALL NOT ir para `api.cursor.com`, para o celular, para Logs, para `conversations.json` nem para a resposta da API. A chave Admin da conta SHALL NOT entrar no `env` da sessão nem em `os.environ`.

#### Scenario: Chave no env da sessão

- **WHEN** a run Claude abre com a chave da conta
- **THEN** as opções da sessão trazem essa chave em `env["ANTHROPIC_API_KEY"]`
- **THEN** `os.environ` não tem `ANTHROPIC_API_KEY` depois da abertura

#### Scenario: Chave Admin fora da run

- **WHEN** a run Claude abre numa conta com chave Admin gravada
- **THEN** as opções da sessão não trazem a chave Admin em nenhum campo de `env`
- **THEN** `os.environ` não tem a chave Admin

#### Scenario: Cursor não recebe a chave Claude

- **WHEN** o espaço é Claude e a janela pede a lista de modelos ou o consumo
- **THEN** nenhum pedido a `api.cursor.com` leva a chave Claude

#### Scenario: Log sem a chave

- **WHEN** a run Claude abre, termina ou falha
- **THEN** a aba Logs não contém a chave
- **THEN** `conversations.json` não contém a chave

### Requirement: Configuração isolada

A sessão SHALL usar `CLAUDE_CONFIG_DIR` em `espacos/<id>/claude/`, dentro do espaço, com modo `0700`, e `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`. A sessão SHALL NOT ler `~/.claude` nem usar o login do claude.ai que houver nesta máquina. `setting_sources` SHALL ser `[]` (nenhuma configuração de arquivo vale, nem a da pasta aberta); o `CLAUDE.md` das pastas do espaço SHALL entrar pelo `append` do prompt.

#### Scenario: Diretório do espaço

- **WHEN** a run Claude do espaço Pesquisa abre
- **THEN** `env["CLAUDE_CONFIG_DIR"]` aponta para `espacos/pesquisa/claude/`
- **THEN** esse diretório existe com modo `0700`
- **THEN** `setting_sources` é `[]` e o `.claude/settings.json` da pasta (`env`, hooks) não vale
- **THEN** o `CLAUDE.md` das pastas do espaço está no `append` do prompt
- **THEN** `env["CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC"]` é `1`

### Requirement: Import só no espaço Claude

O runtime SHALL importar `claude_agent_sdk` só ao abrir ou retomar uma run Claude. O runtime de um espaço Cursor SHALL NOT importar esse pacote.

#### Scenario: Run do Cursor sem import

- **WHEN** o runtime de um espaço Cursor sobe e roda uma run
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

Ao chegar o `ResultMessage`, a porta Claude SHALL entregar `total_cost_usd` e `usage` ao retorno de gasto, com a conta do espaço. Se o valor for acumulado da sessão, a porta SHALL entregar só a diferença desde a resposta anterior. Custo e uso SHALL NOT entrar no fio nem na API do celular.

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

Depois que o runtime do espaço encerra e sobe de novo, inclusive sem janela pelo guia, a continuação de uma conversa Claude SHALL abrir a sessão com `resume` igual ao id gravado e os mesmos `cwd` e `add_dirs` gravados na conversa. SHALL NOT colar o fio antigo no prompt. Sessão que não existe mais SHALL responder que o agente salvo não foi encontrado.

#### Scenario: Retomar

- **WHEN** `conversations.json` tem a conversa `claude-<uuid>` e a pessoa envia texto nela depois de subir de novo
- **THEN** o adaptador Claude abre com `resume` igual a esse uuid e o `cwd` gravado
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

#### Scenario: Adicionar conta Claude

- **WHEN** a pessoa adiciona uma conta Claude em Contas, no Início
- **THEN** o formulário pede nome e chave da API
- **THEN** não há botão de entrar com o claude.ai
- **THEN** o texto «Claude Code» não aparece

### Requirement: Prompt do Claude Code

A sessão SHALL abrir com o prompt de sistema `claude_code` do SDK, e o texto que o workspace acrescenta SHALL ir em `append`. A sessão SHALL NOT abrir com o prompt mínimo do SDK.

#### Scenario: Preset na abertura

- **WHEN** a run Claude abre
- **THEN** `system_prompt` é o preset `claude_code`

### Requirement: Servidores MCP do espaço na run Claude

A run Claude SHALL receber os servidores ligados do espaço, inclusive os de plugin ligado, no formato de `mcp_servers.run_config`, junto com o servidor interno `workspace`. As ferramentas desses servidores e as de `workspace` SHALL estar em `allowed_tools`. `AskUserQuestion` SHALL NOT estar em `allowed_tools`. Servidor desligado, de plugin desligado ou de outro espaço SHALL NOT entrar. A linha de ferramenta MCP SHALL mostrar o nome do servidor como está na aba.

#### Scenario: Servidor ligado

- **WHEN** o espaço Claude tem `github` ligado e `postgres` desligado e a run abre
- **THEN** `mcp_servers` tem `workspace` e `github`, sem `postgres`
- **THEN** `allowed_tools` tem `mcp__workspace__*` e `mcp__github__*`

#### Scenario: Servidor com pasta

- **WHEN** o servidor de comando `lint` tem `cwd` `/home/ana/loja-api` e a run Claude abre
- **THEN** o comando de `lint` em `mcp_servers` começa com `env -C /home/ana/loja-api`
- **THEN** nenhum texto do servidor passa por shell

#### Scenario: Servidor de outro espaço

- **WHEN** outro espaço tem `jira` ligado e a run Claude deste espaço abre
- **THEN** `jira` não está em `mcp_servers`

#### Scenario: Linha do servidor

- **WHEN** chega o uso de `mcp__meu_servidor__buscar` e o servidor na aba se chama `meu.servidor`
- **THEN** a linha mostra a ferramenta `buscar` e o servidor `meu.servidor`

### Requirement: Regras do Cursor na run Claude

Com o interruptor ligado, a run Claude SHALL receber as regras de `.cursor/rules` e o `.cursorrules` de cada diretório do espaço, sem escrever arquivo nos diretórios. Com mais de um diretório, o nome da regra SHALL levar o nome do diretório. Regra com `alwaysApply: true` e o `.cursorrules` SHALL entrar no `append` do prompt. Regra com `globs` ou só com `description` SHALL ser listada na ferramenta `read_rule`, com os globs ou a descrição, e SHALL ser lida por ela. Regra sem nenhum desses campos SHALL NOT entrar. Quando a pasta tem `AGENTS.md` e também `CLAUDE.md`, o `AGENTS.md` SHALL entrar no `append`. Sem `CLAUDE.md`, a ponte SHALL NOT repetir o `AGENTS.md`. O texto da regra SHALL NOT entrar em Logs. Com o interruptor desligado, nenhuma regra do Cursor SHALL entrar.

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

#### Scenario: Regras de dois diretórios

- **WHEN** o espaço tem `loja-api` e `loja-web`, cada um com `.cursor/rules/estilo.mdc` com `alwaysApply: true`
- **THEN** o `append` traz `loja-api/estilo` e `loja-web/estilo`, cada um com o seu texto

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

O adaptador SHALL manter conectados só os clientes das runs em curso e o da conversa em foco. Trocar o foco, ou terminar uma run fora de foco, SHALL desconectar o cliente dessa conversa. A próxima mensagem nela SHALL usar `resume`.

#### Scenario: Troca de aba

- **WHEN** a conversa A está parada, a pessoa passa para a aba B e envia nela
- **THEN** o cliente de A é desconectado
- **WHEN** a pessoa volta para A e envia
- **THEN** o adaptador abre A com `resume`

#### Scenario: Run paralela fora de foco

- **WHEN** a conversa A tem uma run em curso e a pessoa passa para a aba B
- **THEN** o cliente de A continua conectado até a run terminar

### Requirement: Menu / pelo provedor

O menu `/` SHALL listar os comandos e as skills pelo provedor do espaço. Num espaço Cursor, SHALL listar os comandos de `~/.cursor/commands` e `.cursor/commands` e as skills dos grupos Cursor, Plugin, Agente e Suas, e SHALL NOT listar nada de `.claude` nem do grupo Claude. Num espaço Claude, SHALL listar também `.claude/commands` dos diretórios (inclusive de projetos filhos), `~/.claude/commands`, as skills do grupo Claude e as de `.claude/skills/` dos diretórios, e SHALL NOT listar as skills do grupo Cursor. Os comandos de worktree SHALL aparecer nas duas. Com o mesmo nome, a pasta SHALL vencer a máquina e `.claude` SHALL vencer `.cursor`. Tudo o que o menu lista SHALL ser expandido pelo workspace ao enviar. A rota de comandos do celular SHALL seguir o provedor do espaço.

#### Scenario: Comando da pasta

- **WHEN** o espaço é Claude e a pasta tem `.claude/commands/revisar.md`
- **THEN** o menu `/` lista `revisar`
- **THEN** enviar `/revisar` manda o texto do arquivo para a run

#### Scenario: Espaço Cursor só com o Cursor

- **WHEN** o espaço é Cursor e a pasta tem `.claude/commands/revisar.md`, `.claude/skills/testar/SKILL.md` e `.cursor/commands/opsx-fluxo.md`, e `~/.claude/skills` tem `resumir`
- **THEN** o menu `/` lista `opsx-fluxo`
- **THEN** o menu não lista `revisar`, `testar` nem `resumir`
- **THEN** enviar `/revisar` vai para a run sem expansão

#### Scenario: Espaço Claude sem as skills do Cursor

- **WHEN** o espaço é Claude e `~/.cursor/skills-cursor` tem `create-rule`
- **THEN** o menu `/` não lista `create-rule`
- **THEN** o menu lista as skills de `~/.claude/skills`, de Plugin, de Agente e de Suas

#### Scenario: Skill da pasta no espaço Claude

- **WHEN** o espaço é Claude e a pasta tem `.claude/skills/testar/SKILL.md`
- **THEN** o menu `/` lista `testar`
- **THEN** enviar `/testar` manda o texto do `SKILL.md` para a run

#### Scenario: Projeto filho

- **WHEN** o espaço é Claude e a pasta tem `app/.claude/commands/subir.md`
- **THEN** o menu `/` lista `subir`, com o projeto `app` na descrição

#### Scenario: Mesmo nome nos dois

- **WHEN** o espaço é Claude e a pasta tem `.cursor/commands/revisar.md` e `.claude/commands/revisar.md`
- **THEN** o menu lista `revisar` uma vez
- **THEN** enviar `/revisar` manda o texto de `.claude/commands/revisar.md`

#### Scenario: Celular pelo provedor

- **WHEN** o celular pede os comandos de um espaço Cursor
- **THEN** a resposta não traz `revisar` de `.claude/commands`
