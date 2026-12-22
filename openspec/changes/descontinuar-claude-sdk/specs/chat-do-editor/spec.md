## ADDED Requirements

### Requirement: Menu / do chat só com o Cursor

O menu `/` SHALL listar os comandos de `~/.cursor/commands` e `.cursor/commands`, as skills dos grupos Cursor, Plugin, Agente e Suas e os comandos de worktree. SHALL NOT listar nada de `.claude`. Com o mesmo nome, a pasta SHALL vencer a máquina. Tudo o que o menu lista SHALL ser expandido pelo workspace ao enviar, e a rota de comandos do celular SHALL seguir a mesma lista. O app SHALL NOT alterar nada em `.claude`.

#### Scenario: Só o Cursor

- **WHEN** a pasta tem `.claude/commands/revisar.md`, `.claude/skills/testar/SKILL.md` e `.cursor/commands/opsx-fluxo.md`
- **THEN** o menu `/` lista `opsx-fluxo` e não lista `revisar` nem `testar`
- **THEN** enviar `/revisar` vai para a run sem expansão
- **THEN** os arquivos em `.claude` continuam como estavam

### Requirement: Fio antigo com checkpoint

Uma conversa gravada com `uuid` numa linha ou com a nota de arquivos restaurados SHALL abrir sem erro. O `uuid` SHALL ser ignorado, e a nota SHALL NOT ser desenhada nem ir ao celular.

#### Scenario: Linha antiga

- **WHEN** o arquivo de uma conversa tem uma linha `user` com `uuid` e uma linha de estado `checkpoint_restored`
- **THEN** a conversa abre com as mensagens
- **THEN** a tela não mostra «Restore checkpoint» nem a nota

## MODIFIED Requirements

### Requirement: Context Usage só com o que se conta

O menu Context Usage SHALL mostrar apenas linhas com fonte, todas com o rótulo precedido de «~»: Skills (a listagem `nome: resumo` que a run recebe, chars/4), Summarized conversation (o texto da última linha `summary`, chars/4) e Conversation (o texto do fio, chars/4: user, assistant, thinking, tool, plan e question, sem as linhas `status` e sem `summary`). Rules SHALL ficar fora enquanto o projeto não enviar regras ao Cursor: sem fonte, a linha SHALL NOT aparecer. System prompt, Tool definitions, Subagents e a base de MCP SHALL NOT ter constante, e uma linha com zero tokens SHALL NOT aparecer. O limite SHALL vir só do parâmetro `context` do modelo escolhido. Sem esse parâmetro, o menu SHALL mostrar «~N tokens» sem percentual e sem barra, o anel SHALL ficar vazio e SHALL NOT haver limite padrão. Com o parâmetro, o percentual SHALL ser calculado sobre esse limite. Um chat novo, sem mensagem do usuário, SHALL continuar a dizer «Sem uso ainda».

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

## REMOVED Requirements

### Requirement: Conversa Claude no mesmo chat

**Reason**: O provedor `claude` foi descontinuado (ADR-008).
**Migration**: O Claude fica no espaço `claude-extension`, com a aba da extensão.

### Requirement: Modelos do espaço Claude

**Reason**: Sem provedor `claude`.
**Migration**: `model.json` com a chave `claude` é ignorado.

### Requirement: Limite do Cursor fora do espaço Claude

**Reason**: Todo chat do workspace é do Cursor.
**Migration**: As regras do limite do período valem sempre.

### Requirement: Editar no espaço Claude usa fork_session (ponto a confirmar)

**Reason**: Sem provedor `claude`; tasks 2.14 e 2.15 da `chat-completo` descartadas.
**Migration**: «Editar» segue «Editar no Cursor local recomeça num agente novo».

### Requirement: Summarize indisponível no Claude

**Reason**: Sem provedor `claude`.
**Migration**: «Resumir a conversa local».

### Requirement: Restore checkpoint no espaço Claude (ponto a confirmar)

**Reason**: Só existia no provedor descontinuado; task 4.8 da `chat-completo` descartada.
**Migration**: «Fio antigo com checkpoint».

### Requirement: Checkpoint indisponível no Cursor

**Reason**: O botão sai inteiro: não há provedor que restaure.
**Migration**: Nenhuma.
