## Why

Hoje a run local só fala com o Cursor: `sdk_run.py` abre o `cursor-sdk` na pasta cadastrada e a conta em uso vem de `accounts.json`. A pessoa que tem uma chave da API da Anthropic não consegue usar o Claude no chat deste aplicativo. A extensão do Claude Code no painel Extensões não é o caminho: ela abre um segundo painel de agente, fora das conversas que este processo grava e que o celular lista.

Esta change põe o Claude dentro do mesmo runtime. A pessoa cadastra uma conta Claude em Contas, no Início, com a chave da API, e cria um espaço com essa conta. Nesse espaço, a run abre o `claude-agent-sdk` nos diretórios do espaço. O chat, as abas, o histórico, o Parar, a continuação depois de subir de novo e a API do celular continuam os mesmos.

**Depende de `espacos` (#24).** Esta change se implementa depois que `espacos` estiver implementada e arquivada. Ela usa o espaço com conta fixa, os dados em `espacos/<id>/`, as contas em Contas no Início, a aba Detalhes, o guia e a regra de modelos do celular (ADR-006).

Rastreio: RF-003, RF-004, RF-005, RF-007, RF-010, RNF-001, RNF-004, RNF-005.

## What Changes

- Contas, no Início, passa a aceitar dois provedores na mesma lista: Cursor e Claude, com o rótulo do provedor. Adicionar conta, ali e em Novo espaço, pergunta o provedor. A conta Claude pede nome e chave da API, confere a chave na Anthropic antes de gravar e nunca mostra a chave. Trocar, em Detalhes, confere de novo e pede a confirmação de que a chave é da mesma organização. Apagar, em Contas, remove a chave, a chave Admin e o gasto, e deixa os espaços sem conta.
- `accounts.json` ganha o campo `provider` em cada conta. Conta sem o campo continua sendo do Cursor. O arquivo continua `0600`, com `accounts.lock`.
- O provedor fica fixo no espaço: `espaco.json` grava o provedor da conta ao nascer. Escolher conta, para um espaço sem conta, lista só contas do mesmo provedor. Para usar Claude e Cursor nos mesmos diretórios, a pessoa cria dois espaços.
- Novo adaptador `claude_run.py`, com a mesma interface de `sdk_run.py`. Usa `ClaudeSDKClient`, abre a sessão com `cwd` na raiz principal e os outros diretórios em `add_dirs`, envia, direciona com a run em curso, abre outra em paralelo, interrompe no Parar e retoma pelo id da sessão depois de subir de novo.
- O runtime do espaço monta só a porta do seu provedor. `Runs` continua com uma porta só, e não há roteador.
- A chave vai só para o subprocesso do agente, por `ClaudeAgentOptions.env`. O ambiente do processo não recebe a chave. O diretório de configuração do subprocesso fica em `espacos/<id>/claude/` e não lê `~/.claude`.
- O seletor de modelos mostra os modelos Claude num espaço Claude. A troca para o Composer e o aviso de limite não valem nesse espaço.
- A run Claude abre com o prompt de sistema `claude_code` do SDK. Sem ele, o SDK usa um prompt mínimo, sem as instruções de segurança do Claude Code.
- Servidores MCP e plugins são do espaço, e a run Claude recebe os ligados do espaço, com as ferramentas pré-aprovadas.
- «Trazer de outro espaço», na aba MCP e plugins, copia servidores e plugins de outro espaço, sem `secret`, `oauth` nem `Authorization`, desligados e pedindo Entrar. A pasta do plugin instalado é copiada para este espaço.
- A origem Marketplace segue o provedor: `cursor/plugins` para espaço Cursor, `anthropics/claude-plugins-official` para espaço Claude.
- A aba Skills mostra os grupos pelo provedor: espaço Claude troca o grupo Cursor (`~/.cursor/skills-cursor`) pelo grupo Claude (`~/.claude/skills`). Plugin, Agente e Suas valem para os dois.
- As regras de `.cursor/rules` e o `.cursorrules` de cada diretório do espaço entram na run Claude, sem escrever arquivo, com um interruptor na aba Skills.
- No modo Plan, a run Claude para no plano e espera Construir. Trocar modo ou modelo no meio da conversa vale na sessão Claude.
- O celular vê os modelos Claude na lista unida de `/modelos`, com a mesma forma de resposta; a escolha do celular vale para chat novo num espaço Claude, e o chat existente mantém o seu modelo. `/best-of-n` e o menu `/` seguem o provedor do espaço.
- Só os clientes das runs em curso e o da conversa em foco ficam vivos. O instalador confere o `claude-agent-sdk`.
- Detalhes, num espaço Claude, mostra o gasto estimado das runs da conta no mês, em todos os espaços dela, somado do fim de cada resposta em `claude-spend.json`, da máquina, com lock. Com uma chave Admin opcional, mostra também o gasto da organização pela API de uso e custo da Anthropic. O resto (créditos, teto mensal e limites) fica no link do Console. Sem plano, percentagem, sessão nem semanal, que não existem para chave de API.
- A chave Admin é conferida antes de gravar, fica na conta em `accounts.json`, vale para todos os espaços da conta e serve só para ler o gasto. Não entra na run, no celular nem em Logs.
- `claude-agent-sdk` entra no `pyproject.toml`, ao lado do `cursor-sdk`. O import acontece só ao abrir uma run Claude.
- ADR-005 registra o segundo SDK. Ele altera o item 1 do ADR-001 e o item 4 do ADR-004, que diziam «sem outro SDK».

## Non-goals

- A extensão Claude Code no painel Extensões, no Open VSX ou no marketplace da Anthropic. Nada desta change passa por ela.
- Login do claude.ai, OAuth ou uso da assinatura. Produto de terceiro não oferece esse login. Só chave da API do Console.
- Amazon Bedrock, Claude Platform on AWS, Vertex e Foundry. Ficam para depois.
- Tirar, trocar ou reduzir o `cursor-sdk`. O Cursor continua o caminho atual e o padrão.
- Comandos, subagentes e hooks de plugin, e a opção `plugins` do SDK. Do plugin entram só os servidores MCP e as skills.
- Instalar plugin de fonte `npm`, `archive` ou `command`.
- Escrever `CLAUDE.md` ou `.claude/rules` na pasta da pessoa. A ponte das regras é feita na hora da run.
- Parâmetros do modelo Claude (esforço, contexto, velocidade), Context Usage e custo por run no chat.
- Sessão e semanal: são limites da assinatura do claude.ai, que esta change não usa.
- Painel novo ou ícone novo na faixa. Em `docs/design/` só mudam Contas e Novo espaço (`inicio.html`) e a variante Claude de Detalhes (`editor.html`).
- Mudar o provedor de um espaço, ou um espaço com os dois provedores.
- Roteador entre as duas portas no mesmo runtime.

## Capabilities

### New Capabilities

- `claude-na-run`: o adaptador do `claude-agent-sdk`, a chave só no subprocesso, o prompt `claude_code`, os servidores MCP da conta, as regras do Cursor, o mapeamento das mensagens para o fio, o Parar, a continuação e a retomada.

### Modified Capabilities

- `configuracoes-do-editor`: Contas, no Início, aceita conta Claude e confere a chave antes de gravar. Detalhes, num espaço Claude, mostra o gasto das runs da conta e, com chave Admin opcional, o da organização. MCP e plugins ganham «Trazer de outro espaço» e o catálogo pelo provedor. Skills mostra os grupos pelo provedor e o interruptor das regras do Cursor.
- `chave`: a conta fixa do espaço passa a gravar o provedor, e Escolher conta lista só contas do mesmo provedor.
- `chat-do-editor`: o seletor de modelos e o aviso de limite seguem o provedor do espaço.
- `run`: o runtime do espaço monta o adaptador do seu provedor. As regras de entrega (direcionar, enfileirar, paralelo) valem para o Claude.

## Impact

- Código, sobre o que a `espacos` deixar: `copy_store.py`, `spaces.py`, `keys.py`, `editor_settings.py`, `runs.py`, `models.py`, `__main__.py`, `http.py`, `editor-extension/configuracoes.html`, `editor-extension/chat.html` e a página do Início. Também `mcp_servers.py`, `plugins.py`, `commands.py`, `scripts/instalar` e `installer.py`. Também `usage.py` (o `PeriodCache` com outro leitor). Novos: `claude_run.py`, `claude_keys.py`, `rules.py`, `claude_spend.py`, `claude_cost.py`.
- Dados: `provider` em cada conta de `accounts.json` e em `espaco.json`; `claude-spend.json` e `claude-spend.lock` novos na raiz da cópia, da máquina; `espacos/<id>/claude/` por espaço Claude; `adminKey` opcional na conta Claude em `accounts.json`.
- Dependência: `claude-agent-sdk`, que traz o binário nativo do Claude Code no wheel do Linux x86_64.
- Design: `docs/design/inicio.html` (provedor em Contas e em Adicionar conta) e a variante Claude de Detalhes em `docs/design/editor.html`.
- Caderno: ADR-005 (já cita o ADR-006 no item 10), `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md` passam a dizer que há dois SDKs.
- O celular continua na mesma API e não recebe a chave.
- Não se implementa código até que seja pedido.

## Documentação da Anthropic

- https://code.claude.com/docs/en/agent-sdk/overview
- https://code.claude.com/docs/en/agent-sdk/quickstart
- https://code.claude.com/docs/en/agent-sdk/python
- https://code.claude.com/docs/en/agent-sdk/sessions
- https://code.claude.com/docs/en/agent-sdk/mcp
- https://code.claude.com/docs/en/agent-sdk/modifying-system-prompts
- https://code.claude.com/docs/en/memory
- https://code.claude.com/docs/en/plugins/marketplace-reference
- https://code.claude.com/docs/en/agent-sdk/cost-tracking
- https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api
