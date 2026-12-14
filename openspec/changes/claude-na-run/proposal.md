## Why

Hoje a run local só fala com o Cursor: `sdk_run.py` abre o `cursor-sdk` na pasta cadastrada e a conta em uso vem de `accounts.json`. A pessoa que tem uma chave da API da Anthropic não consegue usar o Claude no chat deste aplicativo. A extensão do Claude Code no painel Extensões não é o caminho: ela abre um segundo painel de agente, fora das conversas que este processo grava e que o celular lista.

Esta change põe o Claude dentro do mesmo runtime. A pessoa cadastra uma conta Claude na aba Conta, com a chave da API, e quando essa conta está em uso a run abre o `claude-agent-sdk` na pasta cadastrada. O chat, as abas, o histórico, o Parar, a continuação depois de subir de novo e a API do celular continuam os mesmos.

Rastreio: RF-003, RF-004, RF-005, RF-007, RNF-001, RNF-004.

## What Changes

- A aba Conta passa a aceitar dois provedores na mesma lista: Cursor e Claude. Adicionar conta pergunta o provedor. A conta Claude pede nome e chave da API, confere a chave na Anthropic antes de gravar e nunca mostra a chave. Trocar confere de novo. Apagar remove a chave e os dados dessa conta.
- `accounts.json` ganha o campo `provider` em cada conta. Conta sem o campo continua sendo do Cursor. O arquivo continua `0600`.
- Uma conta em uso por vez, como hoje. O provedor da conversa é o da conta em que ela nasceu. Trocar de conta em Configurações já troca as abas e o histórico do chat.
- Novo adaptador `claude_run.py`, com a mesma interface de `sdk_run.py`. Usa `ClaudeSDKClient`, abre a sessão com `cwd` na pasta, envia, direciona com a run em curso, interrompe no Parar e retoma pelo id da sessão depois de subir de novo.
- Um roteador escolhe o adaptador pela conta da conversa. `Runs` continua com uma porta só.
- A chave vai só para o subprocesso do agente, por `ClaudeAgentOptions.env`. O ambiente do processo não recebe a chave. O diretório de configuração do subprocesso fica no diretório desta cópia, por conta, e não lê `~/.claude`.
- O seletor de modelos mostra os modelos Claude da conta quando a conta em uso é Claude. A troca para o Composer e o aviso de limite não valem para essa conta.
- A run Claude abre com o prompt de sistema `claude_code` do SDK. Sem ele, o SDK usa um prompt mínimo, sem as instruções de segurança do Claude Code.
- Servidores MCP e plugins continuam por conta, e a run Claude recebe os ligados da conta Claude, com as ferramentas pré-aprovadas. Trocar de conta troca essa lista.
- «Trazer da conta», na aba MCP e plugins, copia servidores e plugins de outra conta, sem `secret`, `oauth` nem `Authorization`, desligados e pedindo Entrar.
- A origem Marketplace segue o provedor: `cursor/plugins` para conta Cursor, `anthropics/claude-plugins-official` para conta Claude.
- A aba Skills mostra os grupos pelo provedor: conta Claude troca o grupo Cursor (`~/.cursor/skills-cursor`) pelo grupo Claude (`~/.claude/skills`). Plugin, Agente e Suas valem para os dois.
- As regras de `.cursor/rules` e o `.cursorrules` entram na run Claude, sem escrever arquivo na pasta, com um interruptor na aba Skills.
- No modo Plan, a run Claude para no plano e espera Construir. Trocar modo ou modelo no meio da conversa vale na sessão Claude.
- O celular lista e escolhe modelos Claude pelas mesmas rotas, com a mesma forma de resposta. `/best-of-n` e o menu `/` seguem o provedor.
- Só o cliente da run em curso e o da conversa em foco ficam vivos. O instalador confere o `claude-agent-sdk`.
- Detalhes da conta Claude mostra o gasto estimado das runs deste workspace no mês, somado do fim de cada resposta em `claude-spend.json`. Com uma chave Admin opcional, mostra também o gasto da organização pela API de uso e custo da Anthropic. O resto (créditos, teto mensal e limites) fica no link do Console. Sem plano, percentagem, sessão nem semanal, que não existem para chave de API.
- A chave Admin é conferida antes de gravar, fica na conta em `accounts.json` e serve só para ler o gasto. Não entra na run, no celular nem em Logs.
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
- Painel novo, ícone novo na faixa ou mudança em `docs/design/editor.html`.
- Duas runs ao mesmo tempo, uma de cada provedor. A regra de uma run por vez continua.

## Capabilities

### New Capabilities

- `claude-na-run`: o adaptador do `claude-agent-sdk`, a chave só no subprocesso, o prompt `claude_code`, os servidores MCP da conta, as regras do Cursor, o mapeamento das mensagens para o fio, o Parar, a continuação e a retomada.

### Modified Capabilities

- `configuracoes-do-editor`: a aba Conta aceita conta Claude, confere a chave antes de gravar e mostra em Detalhes o gasto das runs e, com chave Admin opcional, o da organização. MCP e plugins ganham «Trazer da conta» e o catálogo pelo provedor. Skills mostra os grupos pelo provedor e o interruptor das regras do Cursor.
- `chat-do-editor`: o seletor de modelos e o aviso de limite seguem o provedor da conta em uso. A conversa guarda o provedor pela conta.
- `run`: a run escolhe o adaptador pela conta. A regra de uma run por vez vale para os dois provedores.

## Impact

- Código: `copy_store.py`, `keys.py`, `editor_settings.py`, `runs.py`, `models.py`, `__main__.py`, `http.py`, `editor-extension/configuracoes.html`, `editor-extension/chat.html`. Também `mcp_servers.py`, `plugins.py`, `commands.py` e `scripts/instalar`. Também `usage.py` (o `PeriodCache` com outro leitor). Novos: `claude_run.py`, `ports.py`, `claude_keys.py`, `rules.py`, `claude_spend.py`, `claude_cost.py`.
- Dados: `claude-spend.json` novo na raiz da cópia; `adminKey` opcional na conta Claude em `accounts.json`.
- Dependência: `claude-agent-sdk`, que traz o binário nativo do Claude Code no wheel do Linux x86_64.
- Caderno: ADR-005 novo, `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md` passam a dizer que há dois SDKs.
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
