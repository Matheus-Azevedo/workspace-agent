> Esta change não se implementa. As conversas salvas do editor são as que o celular lista e continua. Continuar o mesmo agente depois que o processo sobe de novo ficou em `chat-do-editor`. O texto abaixo é o plano antigo, de quando a conversa vivia só na memória e não aparecia no editor.

## Why

A conversa que o celular abre vive só na memória deste processo. Fechar a janela ou desligar o computador apaga o agente, e no dia seguinte o mesmo pedido vira uma conversa nova. A pessoa ainda não decidiu se isso precisa existir. Esta change guarda a ideia, sem implementar. Ela vem depois de `chat-do-editor`: aquela guarda a conversa enquanto o editor existe. Aqui o celular continua o mesmo `agentId` depois que o processo caiu. O processo continua o runtime. O app continua cliente.

## What Changes

- O celular passa a ver as conversas locais que este processo abriu e que o SDK ainda consegue retomar.
- Uma mensagem seguinte no mesmo `agentId`, depois que o processo subiu de novo, continua essa conversa. O SDK local já guarda o checkpoint na pasta. Este processo guarda o identificador e o nome da pasta, e chama `resume` com o mesmo caminho.
- A lista não traz o texto do pedido nem a chave. A aba Logs continua sem o prompt.

## Capabilities

### New Capabilities

- `retomada`: o celular lista as conversas locais ainda retomáveis e continua uma delas depois que o processo subiu de novo.

### Modified Capabilities

- `run`: a continuação no mesmo agente deixa de depender da memória deste processo. O mesmo `agentId` vale depois de encerrar e subir de novo, quando o SDK ainda tiver o agente naquela pasta.

## Impact

- `src/workspace_agent/sdk_run.py` e o caso de uso da run, mais um arquivo local com o identificador e a pasta. Sem biblioteca nova.
- A escuta da casa ganha a lista para o celular. A janela pequena não vira a tela de conversa. Essa tela é o editor, em `chat-do-editor`.
- Caderno: visão e requisitos passam a dizer que a conversa do celular sobrevive ao encerramento do processo, quando esta change for implementada.

## Non-goals

- Não implementar enquanto a pessoa não pedir.
- Não colar o texto antigo num agente novo.
- Não trocar a run local por um agente de nuvem.
- Não fazer a conversa aparecer na lista do editor desta máquina.
- Não gravar o prompt, a chave nem o segredo no arquivo da lista nem na aba Logs.
