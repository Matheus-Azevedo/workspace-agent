# limpeza-das-conversas

## Por quê

Conversas velhas se acumulam na lista, no computador e no celular. E, nos espaços do Cursor, a lista mostra a mesma data para todas: a do arquivo, que era regravado a cada subida.

## O que muda

- Cada conversa do Cursor guarda a data da última mudança. As de antes desta versão recebem a data do arquivo do próprio Cursor.
- Regravar o mesmo conteúdo não toca o arquivo nem a data.
- Em Espaços, no Início, **Conversas antigas** escolhe o prazo: guardar sempre, 7, 15, 30, 60 ou 90 dias. Vem em guardar sempre. Encurtar o prazo mostra quantas conversas saem e pede confirmação; depois a limpeza não pergunta mais. O valor fica em `conversasDias`, no `guia.json`.
- Nas contas Claude do workspace-agent, o mesmo prazo vai para a limpeza do próprio Claude (`cleanupPeriodDays`).

## Capacidades

- Muda: `espacos`.

## Fora desta change

- A pasta `~/.claude` da conta padrão e os arquivos do Cursor em `~/.cursor`.
