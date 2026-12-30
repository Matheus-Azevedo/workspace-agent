# limpeza-das-conversas

## Por quê

Conversas velhas se acumulam na lista, no computador e no celular. E, nos espaços do Cursor, a lista mostra a mesma data para todas: a do arquivo, que era regravado a cada subida.

## O que muda

- Cada conversa do Cursor guarda a data da última mudança. As de antes desta versão recebem a data do arquivo do próprio Cursor.
- Regravar o mesmo conteúdo não toca o arquivo nem a data.
- `conversasDias` em `guia.json` liga a limpeza: conversa parada há mais dias que isso é apagada, sem perguntar. Vem desligada.
- Nas contas Claude do workspace-agent, o mesmo prazo vai para a limpeza do próprio Claude (`cleanupPeriodDays`).

## Capacidades

- Muda: `espacos`.

## Fora desta change

- Controle na tela do Início para escolher o prazo.
- A pasta `~/.claude` da conta padrão e os arquivos do Cursor em `~/.cursor`.
