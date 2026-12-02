## Context

O celular abre um agente local com `agents.create` e o processo guarda o objeto só em memória (`SdkPort._agents` e `RunBoard`). O journal também é memória. Encerrar o processo perde o handle. O SDK Python, na versão já usada, retoma um agente local com `Agent.resume` ou `client.agents.resume`: o checkpoint fica no disco da pasta, no store da bridge. Um `Agent.create` novo sempre começa outra conversa.

A pessoa pediu para guardar a ideia e não implementar agora.

## Goals / Non-Goals

**Goals:**

- Depois de subir de novo, o celular lista as conversas deste processo que o SDK ainda retoma.
- `POST /runs/{agentId}` no mesmo agente, com o processo novo, continua a conversa.
- O arquivo local tem identificador e pasta. Não tem prompt, chave nem segredo.

**Non-Goals:**

- Implementar antes de a pessoa pedir.
- Colar o histórico num agente novo.
- Agente de nuvem.
- Mostrar a conversa no editor.
- Tela de conversa na janela.

## Decisions

1. Retomar o mesmo agente local, não recriar. A alternativa de gravar o texto e abrir outro agente gasta o contexto de novo e passa a guardar o prompt. A alternativa de nuvem deixa de ver o arquivo modificado neste disco. O checkpoint já é do SDK. Este processo só lembra qual id pertence a qual pasta cadastrada.
2. O arquivo fica ao lado de `folders.json`, modo `0o600`, fora do repositório. Cada item é `agentId` e o nome da pasta. O caminho vem do cadastro atual. Sem nome na lista, a conversa sai da lista.
3. A escuta da casa, com o segredo, ganha `GET /conversas`. A continuação continua `POST /runs/{agentId}`. Se o handle não está na memória, o porto chama `resume` com a mesma `cwd` e a chave que já está neste computador. O domínio não vê o SDK nem o segredo.
4. Se o SDK não achar o agente, a resposta é 404 e o item sai do arquivo. A run nova, criada agora, continua gravando o id ao abrir.

## Risks / Trade-offs

- [O checkpoint do SDK some ou a pasta muda de caminho] → a continuação responde 404 e a lista deixa de oferecer essa conversa. Não há como reconstruir o texto, porque ele não foi copiado.
- [O id fica no disco desta máquina] → o arquivo não leva o prompt. Quem não tem o segredo não lê a lista. O id sozinho não autentica.
- [A bridge precisa da mesma pasta] → `resume` usa o caminho cadastrado agora, não um caminho antigo gravado à parte.

## Migration Plan

Nada migra. Conversas abertas antes desta change não têm id gravado e não aparecem. Rollback é apagar o arquivo e voltar a criar agente novo.

## Open Questions

- A pessoa ainda não confirmou se a retomada será necessária.
- O app ainda não existe. O contrato fica na escuta da casa, para o app futuro consumir.
