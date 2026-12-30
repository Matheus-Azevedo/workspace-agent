# Alterações durante a construção

## 2026-12-14 — compositor sem chip enquanto digita

O Cursor pinta o comando `/` no compositor (contenteditable + `.mention`). Nesta cópia o pedido continua `textarea`, que não estiliza pedaços do texto. O chip amarelo ficou na bolha já enviada e em `docs/design/editor.html`. Trocar o compositor por contenteditable fica fora desta change.

## 2026-12-14 — velocidade

Corte neste app: env de sessão no MCP (evita falha «Missing X server»), cliente por slot com bridge reutilizada, e delta ao vivo já existente. Números Cursor vs cópia ficam na verificação manual; sem atalho que pule modelo, MCP ou texto ao vivo.
