<!-- github-issue: Matheus-Azevedo/workspace-agent#29 -->

## 0. Fake do SDK

- [x] 0.1 Estender `tests/fake_sdk.py`: `wait()`, `cancel()`, `supports()`, `RunResult`, erros tipados, `script`, `fail`, `hang`, `kill_bridge`, contador de `launch_bridge`

## 1. Erro da run com motivo

- [x] 1.1 `_read` espera `run.wait()` e usa o `RunResult`; grava a linha de erro com `message`, `code`, `request_id` (`src/workspace_agent/sdk_run.py`)
- [x] 1.2 Linha de erro entra na gravação da conversa e no documento que a tela lê, com marca de dispensado (`chat.py`, `copy_store.py`, `runs.py`); filtro de segredo e corte de tamanho
- [x] 1.3 Desenhar em `docs/design/editor.html` primeiro o aviso de erro acima do compositor (título, motivo, X, «Tentar de novo» à direita, «Copiar pedido (id)» à esquerda), reusando o componente do aviso de limite; depois `editor-extension/chat.html`, a marca de dispensado na conversa e `runs.py` para o reenvio
- [x] 1.4 Testes sem rede: erro com motivo, exceção no stream, sobrevive ao reinício
- [x] 1.5 Decidir no `code-spec.md` o realinhamento do `.uso-aviso` ao do Cursor (fundo de dropdown, borda sutil, largura do compositor) e aplicar em `editor.html` e `chat.html` se couber nesta change

## 2. Erros tipados e prazo

- [x] 2.1 `_call` mapeia a classe do erro do SDK para um código; `runs.py` traduz em mensagem por código; `retry_after` no limite
- [x] 2.2 Prazo por operação em `_call`; estouro vira `timeout`
- [x] 2.3 `RLock` próprio em `Runs`, solto em volta de `port.*`; `_take` sem bloquear; trava `_inflight` por agente; `chat_wait`/`chat_act` sem `Listener._lock` para `Runs` (`runs.py`, `http.py`)
- [x] 2.4 Testes: cada tipo de erro, bridge pendurada com Parar noutra conversa respondendo

## 3. Bridge relançada

- [x] 3.1 Descartar a lane e relançar; repetir uma vez só `cancel` e a falha dentro de `_launch`; `send`, `steer` e falha tardia de `open`/`resume` não repetem
- [x] 3.2 Lock por slot cobrindo `_ensure_slot` e `_launch`; fechar a lane perdedora
- [x] 3.3 Testes: bridge morta reabre; duas abas no mesmo slot lançam uma bridge; `send` e `open` tardio não repetem

## 4. Cancelar confirmado

- [x] 4.1 `cancel` espera o `Event` da run (disparado no fim do `_read`) com prazo; 504 sem confirmação; só então `cancelled` e liberar
- [x] 4.2 Descartar `pending_followups` com linha no fio; limpar `_inbox`, `_runs`, `_readers`, `_streamed` da run
- [x] 4.3 Testes: confirmado, sem confirmação, fila descartada, estado limpo

## 5. Extensão e gravador

- [x] 5.1 `requestJson` com timeout e `{offline:true}`; `poll` com recuo e aviso à tela (`editor-extension/extension.js`)
- [x] 5.2 Desenhar em `docs/design/editor.html` primeiro a linha de status «Reconectando…» no fio e o aviso «Falha de conexão»; depois em `chat.html`, mais o texto restaurado no envio que falhou e o aviso em Parar e resposta perdidos
- [x] 5.3 `OSError` tratado dentro de `flush`: loga sem conteúdo, mantém a thread de `_loop` viva e não sobe por `on_settled` (`copy_store.py`)
- [x] 5.4 Testes do gravador; roteiro manual da extensão (derrubar o processo com a run em curso)

## 6. Specs, docs, review

- [x] 6.1 Atualizar specs principais `run` e `chat-do-editor` (requisito «Cancelar termina a run» emendado)
- [x] 6.2 Atualizar docs do que o código passou a fazer
- [x] 6.3 `/opsx-code-spec` antes do apply; sincronizar issue; review

## 7. Context Usage sem conversa

- [x] 7.1 Desenhar em `docs/design/editor.html` primeiro o estado «Sem uso ainda» do menu Context Usage (sem percentual, sem barra, sem linhas)
- [x] 7.2 `editor_document` manda `contextUsage: null` quando o fio em foco não tem linha `user` (`runs.py`)
- [x] 7.3 `chat.html`: `desenhaContexto(null)` mostra «Sem uso ainda» e esconde resumo, barra e linhas
- [x] 7.4 Testes: chat novo sem número, com mensagem volta a estimar, restaurado do disco
- [x] 7.5 Spec principal `chat-do-editor` e docs
