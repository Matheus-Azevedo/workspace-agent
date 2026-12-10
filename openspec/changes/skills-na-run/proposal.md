## Why

A aba Skills do editor liga e desliga cada skill sem apagar o arquivo. A run de hoje não olha esse estado: ou não carrega skill nenhuma, ou o plano antigo carregava todas as fontes. A pergunta com alternativas do chat já está em `chat-do-editor`. Falta a escuta entregar essa mesma pergunta ao celular e receber a escolha. A tela que mostra as opções é do app.

## What Changes

- Ao criar o agente local, o processo carrega as skills que estão ligadas: as do usuário, as da pasta escolhida e as dos plugins. O interruptor é lido de `skills.json`, na raiz do diretório desta cópia. Uma skill desligada não entra na run e o arquivo continua. O prompt não recebe a lista colada.
- Quando a run faz uma pergunta com opções, a escuta entrega ao celular autenticado o mesmo texto e as mesmas opções que o chat do editor mostra, e devolve a escolha à mesma run. A run espera essa escolha.
- A tela do Diretório local que mostra as opções fica no app, na change `pergunta-na-conversa`.

## Capabilities

### New Capabilities

- `skills`: a run local carrega as skills ligadas do usuário, da pasta e dos plugins.
- `pergunta`: a escuta entrega a pergunta da run ao celular e recebe a escolha.

### Modified Capabilities

## Impact

- `LocalAgentOptions` em `src/workspace_agent/sdk_run.py` passa a pedir as fontes, limitadas às skills ligadas. Sem biblioteca nova.
- A escuta da casa entrega a pergunta e recebe a escolha. O app desenha as opções.
- Depende da aba Skills em `configuracoes-do-editor` e do cartão de pergunta em `chat-do-editor`.
- Não se implementa código até que seja pedido.

## Non-goals

- Não implementar enquanto a pessoa não pedir.
- Não copiar o arquivo da skill para dentro de cada pasta.
- Não enviar a lista de skills como texto do prompt.
- Não desenhar a tela das opções neste repositório. Ela fica no app.
- Não gravar o texto da skill, a chave nem o segredo no log.
