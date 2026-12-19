## Context

Hoje (antes da `espacos`), o processo Python é o runtime. `sdk_run.py` (`SdkPort`) abre o `cursor-sdk` com runtime `local` e `cwd` na pasta, um par ponte e cliente por conta e pasta. `Runs` (`runs.py`) recebe uma porta só e chama `open`, `send`, `resume`, `live`, `steer`, `pull`, `cancel` e `close`. A conversa nasce na pasta e na conta em uso (`Runs.scope()`), e `conversations.json` grava id do agente, pasta, conta e fio, sem chave.

As contas ficam em `accounts.json`, `0600`, pelo `copy_store.py`. O arquivo guarda a lista, o id em uso e, no topo, uma cópia da chave da conta em uso (`write_accounts`). `read_platform_key` lê essa cópia do topo, e é ela que vai para `api.cursor.com` na lista de modelos (`models.py`), no consumo (`usage.py`) e na run.

A decisão de integrar o Claude já foi tomada: entra pelo runtime, com o pacote Python `claude-agent-sdk` e a chave da API do Console da Anthropic. A extensão Claude Code no painel Extensões fica de fora. O login do claude.ai fica de fora: a Anthropic não permite que produto de terceiro ofereça esse login.

O ADR-004, item 4, diz que não entra outro SDK, e a `CONVENCOES-APP.md` repete. Esta change é o desvio, e o desvio pede o ADR-005.

**Depende de `espacos` (#24), implementada e arquivada antes.** Esta change parte do modelo do ADR-006: cada espaço tem uma conta fixa e um ou mais diretórios, roda no próprio processo e grava em `espacos/<id>/` (`conversations.json`, `mcp.json`, `plugins/`, `skills.json`, `model.json`, `worktrees/`, `editor/`). `Runs.scope()` devolve um `Scope(space_id, space_name, account, roots)` constante. As contas são da máquina, em `accounts.json` com `accounts.lock`, e ficam em Contas, no Início. A janela não troca de conta: a aba de conta é Detalhes, com Trocar só para a mesma conta. O celular fala com o guia, que encaminha ao espaço. `GET /modelos` responde no guia com a união das listas guardadas pelos espaços (`modelos.json`); a escolha do celular vale para chat novo se o espaço tem o modelo, e o chat existente mantém o seu (D11 da `espacos`). O que este documento chamava «a conta em uso» é a conta do espaço. Os trechos de código citados abaixo são os de hoje; na implementação, valem os nomes que a `espacos` deixar.

## Goals / Non-Goals

**Goals:**

- Conta Claude em Contas, no Início, com a chave conferida antes de gravar e nunca mostrada, e espaço Claude criado com ela.
- Run Claude nos diretórios do espaço, no mesmo chat, com Parar, direcionar, continuar e retomar.
- A chave Claude só no subprocesso do agente. Nunca em `api.cursor.com`, no log, no celular ou no ambiente do processo.
- Nenhuma mudança para quem só usa o Cursor.

**Non-Goals:**

- Os itens de Non-goals da `proposal.md`.
- Implementar nesta passagem.

## Decisions

### D1. Provedor por conta, lista mista

Cada conta de `accounts.json` ganha `"provider": "cursor" | "claude"`. Conta sem o campo é `cursor`. Não há migração: o arquivo de hoje continua válido. A chave continua em `key`, no mesmo arquivo `0600`, gravado com `accounts.lock`. Contas, no Início, lista as duas com o rótulo do provedor.

Alternativa recusada: um arquivo irmão `claude-accounts.json`. Partiria Adicionar, Sair, Apagar e o lock em dois lugares.

### D2. Espaço Claude não tem chave do Cursor

Depois da `espacos`, o runtime lê a chave da conta do espaço (`Scope.account`) e não lê mais `active` nem a cópia da chave no topo de `accounts.json`, que ficam só por compatibilidade. Esta change acrescenta duas regras:

- `write_accounts` só copia para o topo a chave de uma conta `cursor`. Com `active` numa conta Claude, o topo fica sem `key`, e um leitor antigo de `read_platform_key` não recebe a chave da Anthropic.
- `account_of(path, id)` devolve id, provedor e chave da conta do espaço. Num espaço Claude, o que fala com `api.cursor.com` (`models.py`, `usage.py`, `/v1/me`) não recebe chave e não roda.

### D3. Provedor fixo no espaço. Sem seletor novo no chat

O provedor é o da conta escolhida em Novo espaço. `espaco.json` grava `provider` junto com a conta, e esse valor não muda. «Escolher conta», que o Início oferece a um espaço sem conta, lista só contas do mesmo provedor. Para usar o Claude e o Cursor nos mesmos diretórios, a pessoa cria dois espaços, e os dois podem rodar ao mesmo tempo, cada um com a sua janela.

Assim toda conversa de um espaço é do mesmo provedor, e uma conversa `claude-…` nunca fica num espaço sem chave Claude para retomar.

No chat, o que muda é o seletor de modelos: num espaço Claude, ele lista os modelos Claude. O compositor ganha só o rótulo do provedor no topo da lista de modelos («Claude Agent»), sem botão novo.

Alternativas recusadas:

- Provedor que segue a conta, com «Escolher conta» de qualquer provedor e as conversas do provedor anterior só para leitura. Exigiria o roteador entre as duas portas, os dois SDKs no mesmo processo e um estado de conversa a mais.
- «Escolher conta» de outro provedor criando um espaço novo com os mesmos diretórios. Pode vir depois; criar outro espaço já resolve.
- Um seletor Cursor ou Claude no compositor. Permitiria conversa de uma conta rodando com o provedor de outra e quebraria «Uma conversa SHALL NOT mudar de conta».

### D4. Uma porta por espaço

O runtime de um espaço sobe com uma porta só, escolhida pelo `provider` de `espaco.json`: `SdkPort()` para Cursor, `ClaudePort(config_dir=espacos/<id>/claude)` para Claude. `Runs` continua com uma porta e não precisa saber o provedor para rotear. `__main__.py` liga `questions`, `servers_for`, `skills_for`, `read_skill` e `on_change` na porta montada. A porta Claude recebe também `rules_for` (D18) e o provedor nas skills (D15).

O id de agente Claude começa com `claude-`; o do Cursor com `agent-`; as abas vazias com `draft-`. Uma conversa restaurada cujo id não é da porta do espaço (só por cópia manual de arquivo) responde como agente salvo não encontrado e não chama a porta.

Alternativa recusada: um `ProviderPorts` na frente das duas portas, escolhendo pelo prefixo do id. Só seria preciso se um espaço pudesse mudar de provedor (D3).

### D5. `ClaudePort` com `ClaudeSDKClient`

Novo `claude_run.py`, espelho de `sdk_run.py`: uma thread com laço `asyncio`, o import de `claude_agent_sdk` dentro dos métodos e um inbox por run que `pull` esvazia. Um `ClaudeSDKClient` por agente, guardado enquanto o processo vive.

| Ação da porta          | Chamada no SDK                                                                                                                                                                             |
| ---------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `open`                 | gera um uuid, monta `ClaudeAgentOptions(session_id=uuid, …)`, `connect()`, `query(prompt)`. O id do agente é `claude-<uuid>`. Uma tarefa lê `receive_response()` até o `ResultMessage`     |
| `send` (run parada)    | `query(prompt)` no mesmo cliente. Novo id de run                                                                                                                                           |
| `steer` (run em curso) | `query(texto)` no mesmo cliente, que entra na próxima fronteira de turno. Se o spike (task 1.2) mostrar que o SDK não aceita, `steer` devolve falso e o chat mostra a recusa que já existe |
| `cancel`               | `interrupt()`. O estado vai a `cancelled`                                                                                                                                                  |
| `resume`               | novo cliente com `ClaudeAgentOptions(resume=uuid, cwd=…, add_dirs=…, …)` gravados na conversa, e `query(prompt)`                                                                           |
| `live`                 | o cliente desse agente está conectado neste processo                                                                                                                                       |
| `close`                | `disconnect()` em cada cliente e o fim do laço                                                                                                                                             |

O id de run é local (`claude-run-<n>`), porque o SDK não tem objeto run. Se o spike mostrar que `session_id` não pode ser fixado na abertura, o adaptador lê o id da sessão no `SystemMessage` de `init` ou no `ResultMessage` e guarda o par id local e sessão no fio, no campo `session`. A decisão de prefixo `claude-` não muda.

Opções fixas da abertura:

- `cwd`: a raiz principal do espaço (`roots[0]`), ou o checkout da worktree, como a run do Cursor depois da `espacos`.
- `add_dirs`: os outros diretórios do espaço, o par do `dirs` do `cursor-sdk`. O spike confirma o nome do campo e que `resume` aceita os mesmos `cwd` e `add_dirs` gravados na conversa.
- `env`: `ANTHROPIC_API_KEY` com a chave da conta do espaço, `CLAUDE_CONFIG_DIR` com `espacos/<id>/claude/` (modo `0700`) e vazio em `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_USE_BEDROCK`, `CLAUDE_CODE_USE_VERTEX` e `CLAUDE_CODE_USE_FOUNDRY`, e `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1`, para o binário embutido não mandar telemetria nem procurar atualização (a confirmar no spike). O `env` do SDK é somado ao ambiente herdado, então o processo não precisa exportar nada.
- `setting_sources=["project"]`: o `CLAUDE.md`, o `.claude/CLAUDE.md`, o `.claude/rules/` e o `.claude/skills/` da raiz principal entram (o spike confere se os de `add_dirs` também entram), como as regras da pasta entram no Cursor. O `~/.claude` da pessoa não entra, nem o login dela.
- `system_prompt={"type": "preset", "preset": "claude_code", "append": <regras do Cursor da D18>}`. Sem `system_prompt`, o SDK usa um prompt mínimo, sem as instruções de segurança do Claude Code; a run deste produto edita arquivos e roda comandos, então usa o preset. O `CLAUDE.md` vem de `setting_sources`, não do preset.
- `include_partial_messages=True`, para o texto chegar aos pedaços.
- `permission_mode`: `plan` no modo Plan; `acceptEdits` nos outros, com `can_use_tool` que aprova as ferramentas, como a run do Cursor já faz sem perguntar. É a paridade com `Runs._sdk_mode`, que só distingue Plan.
- `mcp_servers`: o servidor interno `workspace` (`create_sdk_mcp_server`) com `read_skill` e `read_rule`, mais os servidores ligados do espaço (D14).
- `allowed_tools`: `mcp__workspace__*` e `mcp__<servidor>__*` de cada servidor ligado. O `acceptEdits` não aprova ferramenta MCP; sem essa lista o Claude vê a ferramenta e não consegue chamar. `AskUserQuestion` não entra nessa lista, para passar por `can_use_tool` (D6).
- `model`: o id escolhido, ou nada quando a escolha é Padrão.

### D6. Pergunta com alternativas

O Claude pergunta pela ferramenta `AskUserQuestion`. `can_use_tool` intercepta essa ferramenta, converte `questions[].question`, `options[].label` e `multiSelect` para o formato de `questions.py` (`parse_items`) e chama `Questions.ask`. A run fica segura até a resposta. A volta é `PermissionResultAllow(updated_input={..., "answers": {pergunta: rótulo}})`. Pular devolve `PermissionResultDeny` com a frase «A pessoa pulou a pergunta.» e sem `interrupt`.

### D7. Mensagens do SDK para o fio

| Mensagem do SDK                                | Linha do fio (`RunLine`)                                                                                                                       |
| ---------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `StreamEvent` com `text_delta`                 | `assistant`, `delta=True`                                                                                                                      |
| `StreamEvent` com `thinking_delta`             | `thinking`, `delta=True`                                                                                                                       |
| `AssistantMessage` → `TextBlock`               | `assistant`, se o texto não veio em pedaços                                                                                                    |
| `AssistantMessage` → `ThinkingBlock`           | `thinking`, se não veio em pedaços                                                                                                             |
| `ToolUseBlock` `TodoWrite`                     | `todos`, com `content` e `status` de cada item                                                                                                 |
| `ToolUseBlock` `ExitPlanMode`                  | `plan`, com `input.plan`                                                                                                                       |
| `ToolUseBlock` `mcp__workspace__read_skill`    | `tool` com nome `skill`                                                                                                                        |
| `ToolUseBlock` `mcp__workspace__read_rule`     | `tool` com nome `regra` e o nome da regra                                                                                                      |
| `ToolUseBlock` `mcp__<servidor>__<ferramenta>` | `tool` com o nome da ferramenta e `extra.server` com o servidor, como a linha `mcp` do Cursor                                                  |
| `ToolUseBlock` `AskUserQuestion`               | nenhuma: a pergunta já entrou por `can_use_tool`                                                                                               |
| outro `ToolUseBlock`                           | `tool`, nome da ferramenta e alvo lido de `file_path`, `path`, `pattern`, `command`, `url`, `query` ou `description`. `call` é o `id` do bloco |
| `UserMessage` → `ToolResultBlock`              | atualiza o estado da linha `tool` com o mesmo `call`: `completed`, ou `error` quando `is_error`                                                |
| `ResultMessage`                                | `status`: `finished`, ou `error` quando `is_error`. Custo e uso não entram no fio; vão para o gasto da conta (D24)                             |
| `SystemMessage`                                | nenhuma                                                                                                                                        |

As funções de mapeamento ficam puras e sem import do SDK, como `lines_from_message` e `lines_from_delta`, e leem os campos com `getattr`. O teste usa objetos falsos.

### D8. Validar a chave Claude antes de gravar

Novo `claude_keys.py`. `confirm_claude_key(secret, open_url=None)` faz `GET https://api.anthropic.com/v1/models` com `x-api-key` e `anthropic-version: 2023-06-01`, por `urllib`, como `keys.confirm_account`. 200 é aceita, 401 recusada, 403 proibida, rede ou outro código é offline. A mesma resposta dá a lista de modelos (`id`, `display_name`). Nada é gravado se não for aceita.

A API não devolve nome nem e-mail da conta. O nome é o que a pessoa escreve. O e-mail fica vazio. Detalhes mostra «Chave gravada» e Trocar, nunca a chave nem um pedaço dela.

Adicionar acontece em Contas, no Início, e no formulário de Novo espaço, que perguntam o provedor antes dos campos. Trocar, em Detalhes, confere a nova chave antes de substituir, como na `espacos`. A regra da `espacos` que recusa chave de outra conta compara o e-mail de `/v1/me`; a Anthropic não devolve organização nem e-mail para chave comum, então Trocar na conta Claude pede, antes de gravar, a confirmação «A Anthropic não diz de qual organização é a chave. Use uma chave da mesma organização: os outros espaços desta conta passam a usá-la.».

A conta do Cursor continua sendo gravada como hoje.

### D9. Modelos da conta Claude

A lista vem de `GET /v1/models` com a chave da conta do espaço, na mesma rota da janela que hoje lista os do Cursor. A primeira linha é Padrão: sem `model`, o SDK escolhe. A escolha fica em `espacos/<id>/model.json`, na chave `claude`: a migração da `espacos` copia o `model.json` antigo para todos os espaços, e um id do Cursor no topo do arquivo não pode valer na run Claude. Sem parâmetros de modelo nesta change. `decide_model`, o aviso de limite e a troca para o Composer não rodam para conta Claude, nem em `_prepare_model` nem em `_set_model`.

A API do celular segue a regra da `espacos` (D11), que vale para os dois provedores. O runtime de um espaço Claude guarda a lista Claude em `modelos.json`, e a lista unida do guia passa a trazer os modelos do Cursor e os do Claude. A escolha do celular vale para chat novo só se o espaço tem o modelo: um modelo Claude escolhido no celular abre um chat novo num espaço Cursor com a escolha do espaço, e o contrário também. O chat existente continua com o modelo gravado na conversa. A resposta mantém a forma de `models_document`: os modelos Claude vão com `parameters: []` e `choice.id` continua `"auto"` para Padrão. Assim o app `../cloud-agent` não muda; «Padrão» é só o rótulo no editor.

`/best-of-n` cria um checkout a cada modelo da lista do provedor do espaço, e não da lista guardada do Cursor (`read_models`).

### D10. Detalhes com o gasto, sem consumo inventado

A conta Claude não tem plano, período nem percentagens: a API é paga por token, com créditos. Sessão e semanal são limites da assinatura do claude.ai, que esta change não usa, e não existem para chave de API. Na janela de um espaço Claude, a aba Detalhes mostra inicial, nome, provedor, «Chave gravada» e Trocar (D8), e até três linhas de gasto, cada uma com o rótulo do que mede:

1. «Gasto das runs desta conta em <mês>»: sempre. É a soma local das runs Claude feitas com essa conta neste computador, em todos os espaços dela (D24), em dólar, com «(estimativa)», e os tokens de entrada, saída e cache. Sem run no mês, diz «Nenhuma run Claude neste mês.».
2. «Gasto da organização em <mês>»: só com a chave Admin gravada (D25). É o valor da API de uso e custo da Anthropic, com «(antes dos créditos)» e «Atualizado até <data e hora>». Sem chave Admin, a linha não aparece e fica o link de texto «Adicionar chave Admin».
3. «O resto do consumo (créditos, teto mensal e limites) fica no Console da Anthropic.», com o link `https://platform.claude.com/` e o ícone de abrir fora, no mesmo estilo do link do Cursor.

As duas somas usam o mês em UTC, como a API da Anthropic, para falarem do mesmo período. `usage.py` não lê o consumo do Cursor para conta Claude. Plano, percentagem, renovação, sessão e semanal não aparecem.

Alternativa recusada: só a frase e o link, sem número. Era honesto, mas não respondia «quanto gastei aqui». A chave Admin obrigatória também foi recusada: é uma credencial de administrador da organização inteira, e quem não quer gravá-la ainda vê o gasto das runs.

### D11. Nome na tela

O rótulo é «Claude Agent» no seletor e «Claude» em Contas, no Início, e em Detalhes. A diretriz da Anthropic não permite «Claude Code» nem visual que imite o Claude Code em produto de terceiro.

### D12. Apagar, Sair e Relogar

As transcrições das sessões ficam em `espacos/<id>/claude/`, o `CLAUDE_CONFIG_DIR` do espaço, junto com as conversas que dependem delas. Apagar uma conta Claude, em Contas, segue a `espacos`: remove a chave, a chave Admin, o perfil `browser/<id>/` e a conta de `claude-spend.json`; os espaços dela ficam sem conta, com as conversas e `claude/`. Apagar o espaço remove `espacos/<id>/claude/` com o resto do espaço. Sair tira a chave e deixa o gasto, como deixa as conversas. Relogar renova o perfil do navegador da conta; a conta Claude não tem login no navegador, então Relogar não aparece nela.

### D13. Falhas

- Binário ausente (`CLINotFoundError`): a run responde 502 «A run não começou.» e o log diz «O Claude Agent não foi encontrado nesta máquina.».
- `ProcessError`: a linha `status` vai a `error`. O `stderr` não entra no log, porque pode trazer trecho do ambiente.
- Chave recusada na run: `ResultMessage` com erro vira `status` `error`. O log não traz a chave.

### D14. MCP e plugins do espaço entram na run Claude

Depois da `espacos`, servidores e plugins são do espaço, em `espacos/<id>/mcp.json`, e o OAuth dos servidores é feito pelo próprio workspace (`mcp_servers.py`), com o token indo como cabeçalho `Authorization`. Por isso a run Claude recebe o mesmo que a run do Cursor: `servers_for_run` do espaço, já convertido por `mcp_servers.run_config` (`{"type": "http"|"sse", "url", "headers"}` ou `{"command", "args", "env", "cwd"}`), que é o formato de `mcp_servers` do SDK, salvo o `cwd`: o tipo de servidor de comando do SDK não tem esse campo (spike 1.2), e o adaptador troca o comando por `env -C <cwd> <comando> <args>`, sem shell. `servers_for` vai para a porta do espaço, qualquer que seja.

O nome `workspace` fica reservado ao servidor interno. Um servidor da pessoa com esse nome não é passado à run Claude e o log diz por quê. O SDK troca `.` e espaço por `_` no nome da ferramenta (`mcp__meu_servidor__x`); o adaptador guarda o mapa do nome trocado para o nome da aba, e a linha do fio mostra o nome da aba.

O plugin continua sendo uma embalagem: o workspace abre o plugin e entrega as peças pelos caminhos dele, para as duas runs. Do plugin entram só os servidores MCP e as skills. Comandos, subagentes e hooks de plugin no formato Claude ficam fora, e a opção `plugins` do SDK não é usada: ela carregaria essas peças por fora dos interruptores da aba, sem estado nem linha na aba.

Um espaço Claude novo começa com a lista vazia e com «Trazer de outro espaço» (D16).

### D15. Skills por provedor

`skills.json` continua com as desligadas pelo nome. Depois da `espacos`, `skills.json` é do espaço. O que muda é quais grupos a aba Skills mostra e a run recebe, pelo provedor do espaço:

| Grupo         | Origem                    | Conta Cursor | Conta Claude                                                          |
| ------------- | ------------------------- | ------------ | --------------------------------------------------------------------- |
| Cursor        | `~/.cursor/skills-cursor` | sim          | não: são skills internas do Cursor e citam ferramentas que só ele tem |
| Claude (novo) | `~/.claude/skills`        | não          | sim                                                                   |
| Plugin X      | plugins ligados do espaço | sim          | sim                                                                   |
| Agente        | `~/.agents/skills`        | sim          | sim                                                                   |
| Suas          | `pessoal/`                | sim          | sim                                                                   |

O grupo Claude é lido pelo workspace e entregue por `read_skill`, como os outros. O `~/.claude` não é carregado pelo SDK: o `CLAUDE_CONFIG_DIR` continua isolado, então as skills da pessoa entram e o login e as configurações dela não. As skills de `.claude/skills/` da pasta entram pelo próprio SDK (`setting_sources=["project"]`) e não aparecem na aba, como as da pasta não aparecem para o Cursor.

`run_skills` e `_skills_public` recebem o provedor. Com o mesmo nome em dois grupos, vale o primeiro da ordem da tabela, como já vale hoje (`seen`).

### D16. Trazer de outro espaço

A aba MCP e plugins ganha «Trazer de outro espaço», com a lista dos outros espaços, Cursor ou Claude, com o rótulo do provedor. Escolher um espaço lê o `mcp.json` dele, só para leitura, e copia para este espaço os servidores adicionados à mão e os plugins:

- Servidor: copia `name`, `scope`, `command`, `args`, `cwd`, `env`, `url`, `transport` e `headers` sem `Authorization`. Não copia `secret` nem `oauth`. Chega desligado, com estado `login` quando tem `url` e `next` quando é comando. Ligar faz a conferência de hoje; o de endereço pede Entrar.
- Plugin instalado (do catálogo ou de repositório): a pasta do plugin, em `espacos/<origem>/plugins/`, é copiada para `plugins/` deste espaço (`plugins/claude/<nome>/` quando veio do catálogo Claude), e o plugin é registrado com o caminho novo, desligado. Os servidores do plugin nascem dele como em `_register_plugin`. Os dois espaços ficam independentes: apagar um não quebra o outro.
- Plugin de «Esta máquina»: a pasta é da pessoa e fica fora dos espaços; registra o mesmo `path`, desligado, sem copiar.
- Nome que já existe neste espaço não é copiado. A aba diz quantos vieram e quantos já existiam.
- Nada muda no espaço de origem, que pode estar aberto. Logs registra a cópia sem `env`, cabeçalho ou token.

Alternativas recusadas: plugins da máquina compartilhados entre espaços (mudaria a D2 da `espacos`); reinstalar da origem (pede rede e pode trazer outra versão); deixar plugins fora (obrigaria a instalar de novo).

### D17. Catálogo de plugins por provedor

Num espaço Cursor, a origem Marketplace continua `cursor/plugins`. Num espaço Claude, a origem passa a ser o marketplace oficial da Anthropic, `anthropics/claude-plugins-official`, lido de `.claude-plugin/marketplace.json` (campos `name`, `owner`, `plugins[].name`, `plugins[].source`, `plugins[].description`). O rótulo da origem diz de qual catálogo é.

Fontes que o workspace instala, sempre com `git` e sem executar nada do plugin:

| `source`                                          | Instalação                                                                                         |
| ------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| `"./caminho"`                                     | `sparse-checkout` desse caminho no repositório do marketplace, como `install_marketplace` faz hoje |
| `{"source": "github", "repo", "ref"?, "sha"?}`    | `git clone` de `https://github.com/<repo>`, no `ref` quando houver                                 |
| `{"source": "url", "url", "ref"?}`                | `git clone` da URL, só `https://`                                                                  |
| `{"source": "git-subdir", "url", "path", "ref"?}` | `sparse-checkout` de `path`                                                                        |
| `npm`, `archive`, `command`                       | não instala; a linha diz que essa fonte não é aceita aqui                                          |

A cópia fica em `espacos/<id>/plugins/claude/<nome>/`, separada de `plugins/<nome>/` do catálogo do Cursor, para um plugin trazido de um espaço Cursor (D16) não colidir com um do catálogo Claude de mesmo nome. Repositório e Esta máquina continuam valendo para os dois provedores, e `read_manifest` já aceita `.claude-plugin/plugin.json`.

### D18. Regras do Cursor na run Claude

O Claude lê `CLAUDE.md`, `.claude/CLAUDE.md` e `.claude/rules/` da pasta, e lê `AGENTS.md` só quando não há `CLAUDE.md`. Ele não lê `.cursor/rules`. A ponte é feita na hora da run, sem escrever arquivo na pasta da pessoa. Novo `rules.py`, puro, lê `.cursor/rules/**/*.mdc` e `*.md` e o `.cursorrules` de cada diretório do espaço, e separa pelo cabeçalho do Cursor. Com mais de um diretório, o título no `append` e o nome em `read_rule` levam o nome do diretório (`loja-api/estilo`), para regras de mesmo nome não se confundirem:

| Regra do Cursor                                            | Na run Claude                                                                                                                                |
| ---------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| `alwaysApply: true`, e o `.cursorrules`                    | texto no `append` do preset, com o nome do arquivo como título                                                                               |
| com `globs`                                                | listada na descrição de `read_rule` com os globs: «leia antes de mexer em arquivos que casem com …»                                          |
| só com `description`                                       | listada na descrição de `read_rule` com a descrição                                                                                          |
| sem nada (manual)                                          | não entra, como no Cursor, que pede a menção                                                                                                 |
| `AGENTS.md` da raiz, quando a pasta também tem `CLAUDE.md` | texto no `append`, porque o Claude só lê `AGENTS.md` quando não há `CLAUDE.md`. Sem `CLAUDE.md`, o Claude já lê sozinho e a ponte não repete |

`read_rule(nome)` devolve o texto da regra, com o mesmo limite de tamanho de `read_skill`. O texto da regra não entra no log.

A aba Skills ganha, num espaço Claude, o interruptor «Regras do Cursor na run Claude», ligado por padrão e gravado no `skills.json` do espaço como `"cursorRules": false` quando desligado. Desligar serve para a pasta que já mantém `CLAUDE.md` com o mesmo conteúdo.

### D19. Plano espera Construir

No modo Plan, o Claude termina o plano chamando `ExitPlanMode`, que pede permissão para sair do plano. Aprovar faria o Claude começar a editar sem a pessoa apertar Construir. Por isso, no modo Plan, `can_use_tool` nega `ExitPlanMode` com a frase «O plano foi mostrado; espere Construir.» e sem `interrupt`. O cartão do plano já nasce do bloco da ferramenta (D7), e a run termina.

Construir (`Runs._build`) passa a conversa para Agente e envia «Construa o plano.». No adaptador Claude, esse envio chama `set_permission_mode("acceptEdits")` antes do `query`.

### D20. Modo e modelo seguem a conversa

O Cursor recebe modo e modelo a cada envio. O cliente Claude nasce com opções fixas. Antes de cada `query`, o adaptador compara o modo e o modelo do pedido com os que o cliente está usando: modo diferente chama `set_permission_mode` (`plan` ou `acceptEdits`); modelo diferente chama `set_model`, com `None` para Padrão. `RunRequest` já leva `mode` e `model`; `send` e `steer` passam a levar os dois também para a porta Claude.

### D21. Menu `/` pelo provedor

O menu `/` junta hoje três fontes em `Runs._slash_items`: os comandos de worktree (`BUILTIN_SLASH`), os comandos de `listed_commands` (`~/.cursor/commands` e cada `.cursor/commands` sob a pasta, inclusive de projetos filhos, com `/{projeto}/nome` quando o nome se repete) e as skills de `run_skills`. O texto é expandido antes da porta (`expand_command` e `read_skill`), o que já funciona com o Claude. A rota do celular `GET` de comandos (`Runs.list_commands`) usa o mesmo `listed_commands`.

O provedor do espaço passa a decidir as três fontes:

| Fonte do menu                                      | Conta Cursor | Conta Claude                                                      |
| -------------------------------------------------- | ------------ | ----------------------------------------------------------------- |
| Worktree (`/worktree`, `/best-of-n`…)              | sim          | sim                                                               |
| `~/.cursor/commands` e `.cursor/commands`          | sim          | sim: são comandos do projeto, e a run recebe o texto já expandido |
| `~/.claude/commands` e `.claude/commands` (novo)   | não          | sim                                                               |
| Skills do grupo Cursor (`~/.cursor/skills-cursor`) | sim          | não (D15)                                                         |
| Skills do grupo Claude (`~/.claude/skills`)        | não          | sim (D15)                                                         |
| Skills de `.claude/skills/` da pasta (novo)        | não          | sim                                                               |
| Skills de Plugin, Agente e Suas                    | sim          | sim                                                               |

- `listed_commands(folder, provider)` e `expand_command(folder, prompt, provider)` recebem o provedor. Com `claude`, `_command_dirs` procura também `.claude/commands`, com a mesma busca em projetos filhos e o mesmo `/{projeto}/nome`. Com o mesmo nome, a pasta vence a máquina e `.claude` vence `.cursor`. Com `cursor`, nada de `.claude` é lido.
- O menu e a expansão usam a mesma lista, para nunca listar um comando que não se expande ou o contrário.
- `run_skills(provider)` (D15) alimenta o menu do mesmo jeito que alimenta a run. As skills de `.claude/skills/<nome>/SKILL.md` da pasta entram só no menu da conta Claude; ao enviar `/nome`, o workspace expande o `SKILL.md` como expande as outras. Na run, o SDK também as carrega por `setting_sources=["project"]`.
- A rota de comandos do celular, que o guia encaminha ao espaço, segue o provedor desse espaço, com a mesma forma de resposta.
- O `~/.claude` é lido pelo workspace, como o grupo Claude de skills, e o `CLAUDE_CONFIG_DIR` continua isolado. Os comandos de worktree continuam interceptados antes.

### D22. Clientes vivos

Cada `ClaudeSDKClient` mantém um subprocesso. A spec `run` já permite várias runs ao mesmo tempo (entrega `parallel`), e cada agente usa o próprio cliente. O adaptador mantém conectados só os clientes das runs em curso e o da conversa em foco. Ao trocar o foco, ou quando uma run termina numa conversa fora de foco, o cliente dessa conversa é desconectado. `live` passa a ser falso para ela, e a próxima mensagem usa `resume`, que já existe. `Runs` avisa a porta da troca de foco por `focus(agent_id)`; a porta do Cursor ignora.

### D23. Instalador

Parte dos passos que a `espacos` deixa em `scripts/instalar` e `installer.py`. `scripts/instalar` confere hoje só a versão do `cursor-sdk`. Passa a conferir também a do `claude-agent-sdk`, lida do `pyproject.toml`, e a dizer «workspace-agent, cursor-sdk e claude-agent-sdk no .venv».

A instalação em si não muda: o passo `pacote` já roda `pip install -e .`, que lê o `pyproject.toml`. O que muda é a conferência. Hoje `check_pacote` dá o passo por feito quando o `cursor-sdk` está na versão certa, e aí o `pip install` não roda. Numa máquina já instalada, o `claude-agent-sdk` nunca entraria. Por isso `check_pacote` SHALL falhar também quando o `claude-agent-sdk` falta ou está em outra versão, para o `pip install -e .` rodar de novo.

O rótulo do passo existe em dois lugares, `scripts/instalar` e `STEPS` em `installer.py`, e o teste `test_15_3_script_and_runtime_list_the_same_steps` exige os dois iguais. Os dois mudam juntos.

Depois da instalação, confere se o pacote trouxe o binário do Claude Code, em `claude_agent_sdk/_bundled/claude`, com a versão em `_bundled/claude.version` (spike 1.2); se não trouxe, avisa que a run Claude não abre nesta máquina até o Claude Code nativo estar no `PATH`. O instalador não executa o binário.

### D24. Gasto das runs da conta

O gasto é da conta, não do espaço: dois espaços com a mesma conta Claude somam no mesmo valor. Ao fim de cada resposta, o `ResultMessage` traz `total_cost_usd` e `usage` (`input_tokens`, `output_tokens`, `cache_read_input_tokens`, `cache_creation_input_tokens`). A porta Claude entrega esses números a um retorno `on_spend(conta, sessão, resultado)`, e o runtime soma em `claude-spend.json`, na raiz da cópia, ao lado de `accounts.json` (da máquina, fora de `espacos/`), por conta e por mês UTC:

```json
{
  "pessoal": {
    "2026-12": {
      "costUsd": 0.35,
      "input": 120000,
      "output": 8000,
      "cacheRead": 90000,
      "cacheWrite": 4000,
      "runs": 2
    }
  }
}
```

- A soma é uma função pura, `add_spend` em `claude_spend.py`, testada sem disco. Vários runtimes gravam no mesmo arquivo, então cada gravação segura `claude-spend.lock` (`fcntl.flock`) em volta do ler-somar-gravar, como `accounts.lock` na `espacos`. O arquivo é gravado de modo atômico e não tem chave, segredo, prompt, espaço nem caminho.
- Detalhes, em qualquer espaço da conta, lê o mesmo valor.
- Custo e uso continuam fora do fio (D7) e fora do celular.
- Se o spike mostrar que `total_cost_usd` e `usage` acumulam a sessão em vez do turno, a porta guarda em memória o último valor de cada sessão e soma só a diferença.
- Parar: se `interrupt()` não trouxer `ResultMessage` (spike), o gasto parcial dessa resposta não entra. O rótulo «(estimativa)» cobre essa diferença.
- `total_cost_usd` é o cálculo do SDK pelo preço de tabela. Não desconta créditos e pode diferir da fatura. Por isso o rótulo.
- Apagar a conta, em Contas, tira a conta do arquivo. Sair deixa, como deixa as conversas. Apagar um espaço não mexe no gasto da conta. A conta do Cursor não grava nada aqui.

### D25. Chave Admin opcional e gasto da organização

A chave da run não lê o gasto: os relatórios de uso e custo da Anthropic aceitam só chave Admin (`sk-ant-admin…`), criada por quem administra a organização no Console. A chave Admin é opcional e serve só para essa leitura.

- **Onde fica.** Em `accounts.json` (`0600`), na conta Claude, no campo `adminKey`, gravado com `accounts.lock`. Vale para todos os espaços da conta. Não vai para a cópia do topo, para o `env` da run, para `os.environ`, para o celular, para Logs, para `conversations.json` nem para resposta da API. `secrets_in` passa a juntar `adminKey`, para Logs e o fio esconderem o valor como já escondem `key`. A Anthropic não aceita credencial de administrador na Messages API, então ela nunca substitui `key`.
- **Como entra.** Em Detalhes, o link «Adicionar chave Admin» abre um campo de senha com a frase «A chave Admin vê e muda a organização inteira na Anthropic. O workspace só a usa para ler o gasto do mês.». Gravar confere antes. Trocar confere a nova antes de substituir. «Retirar chave Admin» apaga só ela. Apagar e Sair tiram a conta de `accounts.json`, e a chave Admin sai junto.
- **Conferência.** `confirm_admin_key(secret, open_url=None)`, em `claude_keys.py`, faz `GET https://api.anthropic.com/v1/organizations/analytics/cost?starting_at=<início do mês UTC>` com `x-api-key`, `anthropic-version: 2023-06-01` e `anthropic-beta: analytics-usage-cost-2026-08-24`, por `urllib`. 200 é aceita, e a resposta já vira o primeiro valor. 401 e 403 dizem «Essa chave não é de administrador da organização.»; é o que acontece quando a pessoa cola a chave comum. Rede ou outro código: nada é gravado e a aba diz que não conseguiu conferir.
- **Leitura.** `read_org_cost(admin_key, open_url=None)`, em `claude_cost.py`, faz o mesmo pedido, sem `group_by` e sem `time_bucket_width`, e recebe uma linha para o mês inteiro. `amount` vem em centavos, como texto decimal; a tela mostra em dólar. `data_refreshed_at` vira «Atualizado até …». `data` vazio com `data_refreshed_at` nulo vira «Ainda sem dados do mês na Anthropic.». Se a resposta disser que o relatório não está disponível para a organização, a leitura usa o relatório antigo `GET /v1/organizations/cost_report` do mês, que vai até a última meia-noite UTC. Falha vira «Não foi possível ler o gasto da organização.», sem a resposta em Logs.
- **Quando lê.** Pelo `PeriodCache` de `usage.py`, que já lê em segundo plano e devolve o estado de carregando que Detalhes desenha. Uma instância nova, com o leitor `read_org_cost`, a chave Admin da conta e `ttl` de 15 minutos: os dados da Anthropic chegam com horas de atraso. Sem chave Admin, nada é pedido. O cache é de cada runtime; com dois espaços da conta abertos, são no máximo dois pedidos a cada 15 minutos.

## Risks / Trade-offs

- `steer` pode não ter equivalente direto → spike 1.2; sem ele, a recusa que já existe aparece e nada quebra.
- O subprocesso pode gravar algo derivado da chave em `CLAUDE_CONFIG_DIR` → teste que procura a chave em `espacos/<id>/claude/` depois da run (com SDK falso) e conferência manual no spike.
- `can_use_tool` aprova tudo fora do Plan → é a paridade com a run do Cursor de hoje. Uma aprovação na tela fica para outra change.
- Wheel sem binário em outra arquitetura → `CLINotFoundError` tratado; o README diz para instalar o Claude Code nativo.
- Duas árvores de sessão (`~/.cursor` e `espacos/<id>/claude/`) → a do Claude fica dentro do espaço e sai com Apagar espaço.
- `add_dirs` ausente ou diferente no SDK → spike 1.2; sem ele, a run Claude abre só na raiz principal e o chat diz que os outros diretórios não entram nessa run.
- Vários runtimes somando o gasto da mesma conta → `claude-spend.lock`; sem ele, duas respostas ao mesmo tempo perderiam uma soma.
- Trocar a chave da conta Claude por uma de outra organização → a Anthropic não diz a organização; a confirmação antes de gravar avisa que todos os espaços da conta passam a usá-la.
- Plugin copiado de outro espaço fica desatualizado em relação à origem → é o preço da independência (D16); atualizar continua por espaço.
- `allowed_tools` no modo Plan pode deixar uma ferramenta MCP que escreve passar → spike 1.2; se passar, no Plan só `mcp__workspace__*` entra na lista.
- Servidor de comando com `cwd` → o SDK não tem esse campo (spike 1.2); o adaptador usa `env -C <cwd>` antes do comando, sem shell, e o teste confere que nenhum texto vira comando de shell.
- O pacote traz `mcp`, `starlette` e `uvicorn` para o `.venv` → só entram no import da run Claude; o `pyproject.toml` fixa a versão do `claude-agent-sdk`, e o instalador confere.
- Regra do Cursor duplicada com `CLAUDE.md` → o interruptor da D18.
- Retomar uma conversa fora de foco custa a subida de um subprocesso → aceito pela troca de dez processos por dois (D22).
- Negar `ExitPlanMode` pode fazer o Claude tentar sair do plano de novo → a frase da negação diz para esperar; o spike confere que a run termina.
- Plugin do catálogo do Cursor numa conta Claude, ou o contrário → entram só MCP e skills, que não dependem do provedor; a skill pode citar ferramenta do outro lado, como já acontece hoje.
- Chave Admin é uma credencial da organização inteira → opcional, com a frase do risco no formulário, guardada como a `key` (`0600`, escondida em Logs) e usada só num pedido de leitura. Quem não quer gravá-la fica com o gasto das runs.
- Gasto das runs diferente da fatura → o rótulo «(estimativa)», a linha da organização para quem tem chave Admin e o link do Console.
- `total_cost_usd` acumulado na sessão, ou ausente no Parar → spike 1.2; a D24 já prevê somar a diferença e aceitar a perda no Parar.
- Cópia de `env` em «Trazer de outro espaço» pode levar um valor sensível digitado como variável → o arquivo continua `0600` (`is_private`), a cópia fica na mesma máquina e na mesma pessoa, e o log não traz o valor. `secret`, `oauth` e `Authorization` não são copiados.

## Migration Plan

Sem migração própria; a da `espacos` já correu. Conta sem `provider` é Cursor. `espaco.json` sem `provider` é Cursor: os espaços que a migração da `espacos` criou são todos Cursor, porque antes desta change não havia conta Claude. Conta Claude sem `adminKey` não mostra a linha da organização. `claude-spend.json` ausente é gasto zero. `model.json` sem `claude` usa Padrão num espaço Claude. `conversations.json` e `mcp.json` não mudam de forma. `skills.json` sem `cursorRules` é ligado.

## Open Questions

Respondidas pela parte sem chave do spike (task 1.2, 2026-12-16, `claude-agent-sdk` 0.2.195, Claude Code 2.1.348, Linux x86_64), só lendo o pacote instalado:

- `session_id` existe e vira `--session-id` na abertura; `resume` vira `--resume`. Falta ver numa chamada real que o id fica o pedido (task 1.5).
- `add_dirs` existe (`list[str | Path]`) e vira um `--add-dir` por diretório.
- `type` do servidor de comando é opcional (`McpStdioServerConfig`, «optional for backwards compatibility»). Mas o tipo não tem `cwd`: o `cwd` que `mcp_servers.run_config` devolve não chega ao servidor. O adaptador troca o comando por `env -C <cwd> <comando> <args>` quando há `cwd` (o `env` do coreutils aceita `-C` desde a 8.28), sem shell.
- O binário vem no wheel em `claude_agent_sdk/_bundled/claude` (cerca de 300 MB, executável), com a versão em `_bundled/claude.version`. O instalador confere esses dois arquivos sem executar nada.
- `setting_sources` ausente vira `["user", "project"]`, que leria o `~/.claude` da pessoa. A porta passa `["project"]` sempre, explícito (D5).
- `env` das opções é somado por cima do ambiente herdado e vence nas chaves que define; `CLAUDECODE` é tirado. Por isso as variáveis de provedor vão vazias de propósito (D5).
- O cliente tem `interrupt`, `set_permission_mode`, `set_model`, `query` e `disconnect`; o `ResultMessage` traz `total_cost_usd`, `usage`, `model_usage` e `session_id`.
- Dependências que entram com o pacote: `anyio`, `jsonschema`, `mcp` (que traz `starlette`, `uvicorn` e `pydantic`) e `sniffio`. Python 3.10 ou mais.

Ficam para a parte com chave (task 1.5), sem mudar as decisões acima:

- O `--session-id` pedido é o id que a sessão usa, e `resume` acha a sessão com os mesmos `cwd` e `add_dirs`?
- `query()` durante `receive_response()` entra como direcionamento?
- `interrupt()` fecha a resposta com `ResultMessage` ou só encerra o iterador? Se fecha, traz `total_cost_usd`?
- `total_cost_usd` e `usage` do `ResultMessage` são do turno ou acumulados da sessão, com `ClaudeSDKClient` e depois de `resume`?
- No modo Plan, `allowed_tools` com `mcp__<servidor>__*` deixa passar ferramenta MCP que escreve?
- Negar `ExitPlanMode` no modo Plan termina a run com o plano?
- `set_permission_mode` e `set_model` entre dois `query` valem para o turno seguinte?
- `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` é respeitado pelo binário embutido?
- O `CLAUDE.md` e o `.claude/` dos diretórios em `add_dirs` entram com `setting_sources=["project"]`?
- Dois `ClaudeSDKClient` com runs ao mesmo tempo no mesmo processo funcionam sem interferir (entrega `parallel`)?
