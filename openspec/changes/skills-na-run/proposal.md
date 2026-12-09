## Why

A run local só vê a pasta escolhida no celular. As skills desta máquina, como a de PDF, e o formulário de perguntas deste chat ficam de fora. A pessoa pediu para guardar a evolução, sem implementar. Esta change vem depois de `chat-do-editor` e é a última da fila. O cartão de pergunta da IDE está naquela change. Aqui ficam a skill na run e a pergunta no celular. Continuar o mesmo agente depois que o processo sobe de novo também está em `chat-do-editor`. A change `retomar-conversa` foi retirada. O processo continua o runtime. O app continua cliente.

## What Changes

- Ao criar o agente local, o processo pede as fontes `user`, `project` e `plugins`. A run passa a usar as skills dessa máquina e as da pasta aberta. A skill de PDF entra por esse caminho e o trabalho acontece neste computador.
- Quando a run faz uma pergunta com opções, o celular mostra a pergunta e as opções e devolve a escolha. A run espera essa escolha. Uma linha com o nome da ferramenta não basta.

## Capabilities

### New Capabilities

- `skills`: a run local carrega as skills do usuário, da pasta e dos plugins ao abrir.
- `pergunta`: o celular mostra a pergunta com opções e devolve a resposta à run.

### Modified Capabilities

## Impact

- `LocalAgentOptions` em `src/workspace_agent/sdk_run.py` ganha `setting_sources`. Sem biblioteca nova.
- A escuta da casa entrega a pergunta ao celular e recebe a escolha. O app mostra as opções.
- Caderno: a visão passa a citar skills e perguntas quando esta change for implementada.

## Non-goals

- Não implementar enquanto a pessoa não pedir.
- Não copiar o arquivo da skill para dentro de cada pasta.
- Não enviar a lista de skills deste chat como texto do prompt.
- Não colocar o formulário só na janela do workspace.
- Não gravar o texto da skill, a chave nem o segredo no log.
