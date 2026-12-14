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
- Detalhes da conta Claude não mostra consumo inventado. Diz numa frase que o consumo fica no Console da Anthropic e traz o link.
- `claude-agent-sdk` entra no `pyproject.toml`, ao lado do `cursor-sdk`. O import acontece só ao abrir uma run Claude.
- ADR-005 registra o segundo SDK. Ele altera o item 1 do ADR-001 e o item 4 do ADR-004, que diziam «sem outro SDK».

## Non-goals

- A extensão Claude Code no painel Extensões, no Open VSX ou no marketplace da Anthropic. Nada desta change passa por ela.
- Login do claude.ai, OAuth ou uso da assinatura. Produto de terceiro não oferece esse login. Só chave da API do Console.
- Amazon Bedrock, Claude Platform on AWS, Vertex e Foundry. Ficam para depois.
- Tirar, trocar ou reduzir o `cursor-sdk`. O Cursor continua o caminho atual e o padrão.
- Servidores MCP externos e plugins na run Claude. A aba MCP e plugins continua do Cursor nesta change e diz isso para a conta Claude.
- Parâmetros do modelo Claude (esforço, contexto, velocidade), Context Usage e custo por run na tela.
- Painel novo, ícone novo na faixa ou mudança em `docs/design/editor.html`.
- Duas runs ao mesmo tempo, uma de cada provedor. A regra de uma run por vez continua.

## Capabilities

### New Capabilities

- `claude-na-run`: o adaptador do `claude-agent-sdk`, a chave só no subprocesso, o mapeamento das mensagens para o fio, o Parar, a continuação e a retomada.

### Modified Capabilities

- `configuracoes-do-editor`: a aba Conta aceita conta Claude, confere a chave antes de gravar e mostra Detalhes sem consumo inventado.
- `chat-do-editor`: o seletor de modelos e o aviso de limite seguem o provedor da conta em uso. A conversa guarda o provedor pela conta.
- `run`: a run escolhe o adaptador pela conta. A regra de uma run por vez vale para os dois provedores.

## Impact

- Código: `copy_store.py`, `keys.py`, `editor_settings.py`, `runs.py`, `models.py`, `__main__.py`, `http.py`, `editor-extension/configuracoes.html`, `editor-extension/chat.html`. Novos: `claude_run.py`, `ports.py`, `claude_keys.py`.
- Dependência: `claude-agent-sdk`, que traz o binário nativo do Claude Code no wheel do Linux x86_64.
- Caderno: ADR-005 novo, `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md` passam a dizer que há dois SDKs.
- O celular continua na mesma API e não recebe a chave.
- Não se implementa código até que seja pedido.

## Documentação da Anthropic

- https://code.claude.com/docs/en/agent-sdk/overview
- https://code.claude.com/docs/en/agent-sdk/quickstart
- https://code.claude.com/docs/en/agent-sdk/python
- https://code.claude.com/docs/en/agent-sdk/sessions
