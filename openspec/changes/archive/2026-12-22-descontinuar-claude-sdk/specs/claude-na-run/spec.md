## REMOVED Requirements

### Requirement: Run Claude nos diretórios do espaço

**Reason**: O provedor `claude` foi descontinuado (ADR-008).
**Migration**: Criar um espaço `claude-extension`, como em `claude-extensao`. O espaço antigo segue `espacos`, «Provedor claude descontinuado».

### Requirement: Chave só no subprocesso

**Reason**: Não há mais subprocesso do Claude Agent.
**Migration**: A chave gravada fica em `accounts.json` até a pessoa apagar a conta; o processo não a usa.

### Requirement: Configuração isolada

**Reason**: Não há mais sessão do `claude-agent-sdk`.
**Migration**: `espacos/<id>/claude/` fica no disco até a pessoa apagar o espaço.

### Requirement: Import só no espaço Claude

**Reason**: Nenhum espaço importa o pacote.
**Migration**: `run`, «Processo sem o claude-agent-sdk».

### Requirement: Mensagens no fio

**Reason**: Não há mais mensagens do `claude-agent-sdk`.
**Migration**: O fio segue o Cursor, como em `run` e `chat-do-editor`.

### Requirement: Custo do fim da resposta

**Reason**: Só a porta Claude entregava custo.
**Migration**: `claude-spend.json` fica no disco e deixa de ser lido.

### Requirement: Pergunta segura a run

**Reason**: `AskUserQuestion` era da porta Claude.
**Migration**: A pergunta com alternativas do Cursor continua.

### Requirement: Direcionar, continuar e Parar

**Reason**: Sem porta Claude.
**Migration**: As regras da spec `run` valem para o Cursor.

### Requirement: Retomar depois de subir de novo

**Reason**: Sem porta Claude.
**Migration**: A conversa antiga fica em `conversations.json` e não é retomada.

### Requirement: Falha do Claude Agent

**Reason**: Sem binário e sem subprocesso.
**Migration**: Nenhuma.

### Requirement: Sem login do claude.ai

**Reason**: Não há mais conta por chave. O login do plano é da extensão.
**Migration**: `claude-extensao`, «Sem credencial da Anthropic no workspace».

### Requirement: Prompt do Claude Code

**Reason**: Sem sessão do SDK.
**Migration**: Nenhuma.

### Requirement: Servidores MCP do espaço na run Claude

**Reason**: Sem run Claude.
**Migration**: MCP do espaço continua no Cursor; «Trazer de outro espaço» copia os do espaço antigo.

### Requirement: Regras do Cursor na run Claude

**Reason**: Sem run Claude.
**Migration**: Nenhuma; a extensão usa a configuração dela.

### Requirement: Plano espera Construir

**Reason**: Sem porta Claude.
**Migration**: O plano do Cursor continua.

### Requirement: Modo e modelo seguem a conversa

**Reason**: Sem cliente do `claude-agent-sdk`.
**Migration**: Modo e modelo do Cursor continuam.

### Requirement: Clientes vivos

**Reason**: Sem cliente do `claude-agent-sdk`.
**Migration**: Nenhuma.

### Requirement: Menu / pelo provedor

**Reason**: Só o Cursor tem menu `/` no chat do workspace.
**Migration**: `chat-do-editor`, «Menu / do chat só com o Cursor».
