## Why

Quatro falhas separam o chat desta cópia do Cursor nesta máquina: o MCP `chrome-devtools` sobe sem o ambiente da sessão gráfica e não abre o Edge; uma segunda run é recusada com 409 enquanto outra trabalha; o comando `/` no fio usa a cor de link em vez do chip amarelo do Cursor, e os links não batem com `textLink`; a run parece mais lenta, em parte porque o MCP falha sem ecrã e porque o cliente da bridge pode trocar de pasta com duas runs ao mesmo tempo.

A change `claude-na-run` ainda aberta falava em uma run por vez. Esta correção passa a permitir mais de uma run ao mesmo tempo, nos dois provedores, como no Cursor.

Rastreio: RF-003, RF-004, RF-005, RNF-001, RNF-004.

## What Changes

- A run entrega a cada MCP stdio o ambiente da sessão gráfica (`DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `PATH`) quando existirem no processo; o `env` gravado no servidor sobrescreve só as chaves que define. Nada disso vai para `mcp.json` nem para a tela ou o log.
- `probe_stdio` e a config que a run manda ao SDK veem o mesmo ambiente de sessão.
- `POST /runs` e o envio numa aba nova abrem outro agente enquanto outra run está `running` (201). O 409 «Já existe uma run.» some desse caminho.
- Na conversa cuja run está `running`, enviar continua sendo `steer`. Parar cancela só a conversa em foco.
- O menu `/` segue o estado da conversa em foco (não um sinal global errado).
- Com duas runs, `SdkPort` usa o cliente da conta e pasta de cada agente, não o da última pasta aberta.
- Comando slash no chat vira o chip do Cursor (fundo e texto amarelos). Links do fio ficam como `textLink` do Cursor (sem sublinhado em repouso). `docs/design/editor.html` acompanha.
- Medir a velocidade contra o Cursor na mesma pasta/conta/modelo e cortar atraso deste app (bridge por slot, MCP com ecrã, cliente por agente, delta ao vivo). Se o resto for da conta ou do modelo, dizer com números.

## Capabilities

### New Capabilities

_(nenhuma)_

### Modified Capabilities

- `run`: várias runs ao mesmo tempo; MCP stdio com ambiente de sessão; cliente por agente/pasta/conta.
- `chat-do-editor`: segunda aba envia com outra run em curso; Parar só a foco; slash da conversa em foco; chip de comando e links iguais ao Cursor.
- `configuracoes-do-editor`: o probe MCP e a run veem o mesmo ambiente de sessão; a aba não mostra env de sessão.

## Impact

- Specs principais `run` e `chat-do-editor` deixam de exigir uma run só.
- `claude-na-run` permanece aberta; a regra de uma run por vez dessa change deixa de valer frente a esta.
- Testes que esperam 409 na segunda run passam a esperar 201 e dois agentes.
- Superfície: `mcp_servers.py`, `sdk_run.py`, `runs.py`, `chat.html`, `chat.py`, `docs/design/editor.html`, docs e testes.

## Non-goals

- Instalar Node no sistema ou symlink em `/usr/bin`.
- Gravar `DISPLAY`/`WAYLAND_DISPLAY` em `mcp.json`.
- Mostrar comando, env ou segredo na tela ou no log.
- Inventar teto artificial de runs.
- Mudar modelo, conta ou atalho que pule MCP/regra/texto ao vivo.
- Commitar ou fazer push de `src/`/`tests/` neste passo do fluxo.
- Rodar pytest antes de `testar`.
