<!-- github-issue: Matheus-Azevedo/workspace-agent#31 -->

## 0. Fake do SDK

- [x] 0.1 `tests/fake_sdk.py`: `usage` no `RunResult`, classes `TokenUsage` e `SDKUsageMessage`, e `usage` entregue pelo stream e por `wait()`
- [x] 0.2 `FakeRun.events()` com `offset` em string (opaco) e `observe(after_offset)` que reproduz só o que vem depois; `messages()` segue igual
- [x] 0.3 `FakeClient.get_run(run_id)` e `FakeClient.list_runs()`; run sem dono devolvida como órfã fechada; status terminal, `running` e `expired` configuráveis
- [x] 0.4 `FakeAgent.summarize()` com stream de `SDKSummaryMessage` (`SummaryStarted/CompletedUpdate`), `ConfigurationError` no cloud, `BadRequestError` sem conversa salva e falha injetável
- [x] 0.5 `supports()` com as capacidades novas (`summarize`, `observe`, `get_run`, `fork`, `checkpoint`), ligáveis por teste
- [x] 0.6 Fake do `claude_agent_sdk`: `fork_session`, `resume_session_at`, `resume_drops_turn`, `uuid` por mensagem e `rewind_files(user_message_id)` (`tests/fake_claude.py`, não `fake_sdk.py`)
- [x] 0.7 Armazém de checkpoint opcional no fake: guarda o estado dos arquivos por `uuid` e o devolve em `rewind_files`
- [x] 0.8 Os portos em Python puro dos testes de `Runs` (`_Port`, `_FakePort`, `_ResumePort`) ganham `summarize`, reanexar (`get_run`/`observe`) e `rewind`; o `FakeAgent` passa a registrar os agentes criados (o prompt semeado já é aceito); o produto decide `observe`/`summarize` pela presença do método, não pelo `supports()` real, que é fixo (`tests/`)
- [x] 0.9 Testes do próprio fake (offset reproduz o sufixo, `get_run` órfã, `summarize` com falha, `rewind_files` restaura), sem rede

## 1. Fase 1 — A e G

- [x] 1.1 A: desenhar em `docs/design/editor.html` primeiro o menu Context Usage honesto (rótulos com «~», linhas sem fonte ausentes, «~N tokens» sem percentual e anel vazio quando não há limite)
- [x] 1.2 A: `context_usage` perde as constantes (system 690, ferramentas 4.500, subagents 1.400, MCP) e conta Conversation (sem linhas `status`) e Skills (a listagem `nome: resumo` que a run recebe, `skills_listing` extraída de `_skill_description`), chars/4, com «~»; a linha Rules sai por padrão (o projeto não envia regras ao Cursor) (`chat.py`, `__main__.py` `context_bits`)
- [x] 1.3 A: sem o parâmetro `context` no modelo não há limite: devolver tokens sem percentual e sem o 256.000 padrão em `_context_limit`; o espaço Claude segue com `contextUsage: null` (`chat.py`, `runs.py`)
- [x] 1.4 A: `chat.html` desenha o menu novo (linhas ausentes somem, «~», sem percentual, anel vazio) conforme o desenho
- [x] 1.5 A: testes sem rede: chat novo, linha sem fonte some, Skills pelo texto entregue, modelo sem `context` sem percentual, espaço Claude sem número, nenhuma constante antiga no resultado
- [x] 1.6 A: usar `tokenDetails` reais (`used_tokens`, `max_tokens`, sem «~», resto como detalhe por categoria) se `run.conversation()` ou a bridge os entregar; sem isso nada muda (ponto a confirmar) — **Testado pela pessoa no editor real em 2026-12-22**, sem achado relatado; o código não mudou.
- [x] 1.6b A: religar a linha «~Rules» só se o SDK real confirmar que o agente local carrega `.cursor/rules` (e quais: `alwaysApply`/`globs`); sem confirmação a linha continua fora (ponto a confirmar) — **Testado pela pessoa no editor real em 2026-12-22**, sem achado relatado; o código não mudou.
- [x] 1.7 G: decidir no desenho se o rascunho por aba muda algo visível; se mudar, desenhar em `docs/design/editor.html` antes de `chat.html`
- [x] 1.8 G: `composerDraft` em `chat.html`: `Map` agente → texto com `vscode.getState/setState` e debounce, carregado no `select`, salvo na aba que sai, com a época do processo (o `draft-N` reinicia), TTL e limite de entradas (valores no `code-spec.md`), descartado ao fechar a aba ou apagar a conversa
- [x] 1.9 G: ajustar `editor-extension/extension.js` só se o `getState/setState` ou o recarregar do webview pedir; nada do rascunho vai ao backend, ao celular nem aos logs
- [x] 1.10 G: testes: texto não vaza entre abas; sobrevive à troca de aba e ao recarregar o webview; descartado ao fechar; teste em node com `vscode` falso; o rascunho «não vai ao backend» (nem no payload, nem em `conversations.json`, nem em log)

## 2. Fase 2 — D e F

- [x] 2.1 D: desenhar em `docs/design/editor.html` primeiro a linha `summary` no fio, o item «Summarize» no menu `/` e o estado desabilitado com o motivo (Claude)
- [x] 2.2 D: `SdkPort.summarize(agent)` chama `agent.summarize()` com prazo, lê o stream de `SDKSummaryMessage` e devolve o texto do `result`; `ConfigurationError` (cloud) e `BadRequestError` (sem conversa) viram mensagem própria (`sdk_run.py`)
- [x] 2.3 D: ação `summarize` em `Runs`: usa `_inflight` e `_io()` como `send`, recusa com run em curso, conversa vazia não faz nada, grava a linha `summary` no fio e na conversa (`runs.py`, `domain.py`)
- [x] 2.4 D: compositor reconhece `/summarize` e `/compact` sem enviar mensagem; item «Summarize» no menu `/`, desabilitado com o motivo no Claude (`chat.py`, `chat.html`)
- [x] 2.5 D: `context_usage` liga a linha «Summarized conversation» ao tamanho do texto-resumo (`chat.py`)
- [x] 2.6 D: testes com `tests/fake_sdk.py`: resumo feliz, cloud, sem conversa, falha injetável, run em curso recusada, Claude desabilitado, linha de contexto atualizada
- [x] 2.7 F: desenhar em `docs/design/editor.html` primeiro «Editar» na mensagem do usuário (hover), a edição no lugar do balão com «Edit message...» (Enter envia, Esc cancela) e o botão desabilitado com run em curso
- [x] 2.8 F (sub 1, identidade da linha): ação `edit {line, text}` com o índice da linha `user` mais o texto original; aviso «O fio mudou» se não bater; o `code-spec.md` decide se vira id estável (`runs.py`, `domain.py`)
- [x] 2.9 F (sub 3, truncar fio e gravação): remover as linhas a partir da editada no `board` e substituir o registro em `conversations.json`, com `pending_followups` descartada e «Fila descartada» no fio (`runs.py`, `copy_store.py`)
- [x] 2.10 F (sub 5, bloqueio): aviso «Pare a run antes de editar» com run em curso; durante o `edit` vale `_inflight` e `cancelar` não é barrado (`runs.py`)
- [x] 2.11 F (sub 4, agente novo semeado no Cursor local): montar a transcrição das mensagens anteriores com limite de caracteres (corte do mais antigo e aviso no fio), `open` do agente novo com ela e trocar o agente da aba como o primeiro envio (`create` + `drop_agent`, `runs.py:1305-1313`; não existe rebind), marcar o registro antigo `retired` e religar aba e histórico ao `agentId` novo pelo rebind existente; editar a primeira mensagem abre agente limpo (`runs.py`, `sdk_run.py`)
- [x] 2.12 F: confirmar o tamanho máximo do prompt de contexto do agente semeado no SDK real (ponto a confirmar) — **Testado pela pessoa no editor real em 2026-12-22**, sem achado relatado; o código não mudou.
- [x] 2.13 F (sub 6, celular): o `agentId` novo aparece na próxima listagem e a conversa antiga não fica duplicada na lista (`runs.py`, `http.py`)
- [x] 2.14 F (sub 2, uuid por mensagem, só Claude): capturar o `uuid` da mensagem do usuário e do assistente no `claude_run.py` e gravá-lo na linha (`extra`), sem ir ao celular nem aos logs (ponto a confirmar) — **Descartada em 2026-12-22:** o provedor `claude` (claude-agent-sdk) foi descontinuado; ver a change `descontinuar-claude-sdk`.
- [x] 2.15 F: edição no espaço Claude com `resume`, `fork_session=True`, `resume_session_at` e `resume_drops_turn` (ponto a confirmar) (`claude_run.py`) — **Descartada em 2026-12-22:** o provedor `claude` (claude-agent-sdk) foi descontinuado; ver a change `descontinuar-claude-sdk`.
- [x] 2.16 F (sub 7, fake): `FakeAgent` aceita o prompt semeado e o fake do `claude_agent_sdk` expõe `fork_session` (`tests/fake_sdk.py`)
- [x] 2.17 F: `chat.html` com «Editar», edição no lugar do balão, envio pela ação `edit` e botão desabilitado com run em curso, conforme o desenho
- [x] 2.17b F e D: `edit` e `summarize` entram em `PRAZO_DA_ACAO` na extensão (hoje cairiam em 15 s), sempre maiores que o prazo do backend; `data-line` das mensagens em wrapper, sem quebrar `fioTemPedido` (`editor-extension/extension.js`, `chat.html`)
- [x] 2.18 F: testes: índice trocado dá 409, texto trocado dá 409, truncar remove o fio e a gravação, fila descartada, run em curso recusa, agente novo semeado, primeira mensagem sem contexto, celular sem duplicata, `cancelar` noutra conversa durante um `edit` pendurado

## 3. Fase 3 — B

- [x] 3.1 Medidores e testes de linha de base, escritos para falhar antes de mexer: contadores de `_blocks`, de `chat_document`, bytes de payload e bytes gravados (`tests/`)
- [x] 3.2 E/S de `editor_document` fora da trava `_state`: `_slash_items`, `context_bits` (`rules_text`, `run_skills`, `servers_for_run`) e `read_models` (no espaço Claude faz rede síncrona sob `_state`) cacheados com invalidação por mtime ou por ação, ou lidos fora da trava (`runs.py`, `chat.py`)
- [x] 3.3 Testes de concorrência da 3.2: duas leituras de `editor_document` simultâneas; cancelar noutra conversa enquanto a E/S está pendurada
- [x] 3.4 Cache por linha no `thread_view` (função pura, chave `(kind, state, text, name, extra serializado, live)`; blocos que agrupam usam a tupla dos itens mais `current`); o LRU do markdown fica e só o texto fechado é cacheado (`chat.py`)
- [x] 3.5 Testes do cache: linha inalterada não é refeita, linha alterada é, estado parcial do streaming não fica guardado, saída idêntica à anterior
- [x] 3.6 Coalescer no `chat_wait`: depois de acordar espera 50–100 ms fora de `_state` para juntar o resto; `Changes.bump` e o gravador ficam como estão (`runs.py`, `http.py`)
- [x] 3.7 Testes do coalescer: vários deltas seguidos dão um refazer só, latência até a janela, gravador não afetado
- [x] 3.8 Servidor manda `top` só com os campos cuja assinatura mudou (`models`, `modes`, `slash`, `search`, `tabs`, `history`, `steps`, `contextUsage`, `placeholder`, `emptyText`, `modelsLabel`); os voláteis seguem sempre; cliente sem `rev` recebe tudo (`chat.py`, `http.py`)
- [x] 3.9 Testes do servidor: campo inalterado ausente, campo alterado presente, voláteis sempre, cliente sem `rev`
- [x] 3.10 Front: campo ausente em `top` significa «igual» (`chat.html`, `extension.js`); teste em node com payload parcial
- [x] 3.11 Gravação por conversa (por último): `conversations.json` vira índice com os metadados e o fio de cada conversa vai para `espacos/<id>/conversations/<agentId>.json`, troca atômica por arquivo (tmp, fsync, replace); `_redact` e `_HIDDEN` valem em cada arquivo (`copy_store.py`)
- [x] 3.11b `on_settled = writer.flush` deixa de rodar com `_state` preso (`runs.py:531`, `:725`): o flush é chamado depois de soltar a trava; teste de concorrência (gravar enquanto outra conversa recebe delta)
- [x] 3.12 `dirty` por `agent_id` com lock pequeno próprio (não `_state`); `on_lines` e `on_settled` dizem qual agente mudou; falha de disco mantém o `dirty` armado (`copy_store.py`, `runs.py`)
- [x] 3.13 Leitura retrocompatível em `read_conversations`: aceita o arquivo antigo com `thread` inline e o novo só com índice (`copy_store.py`)
- [x] 3.14 Migração na primeira gravação: arquivos das conversas antes, índice por último (`copy_store.py`)
- [x] 3.15 Os quatro leitores passam por `read_conversations` e leem os dois formatos: `Runs.restore`, `guide.py`, `lobby.py`, `migration.py`
- [x] 3.16 Testes: arquivo antigo, arquivo novo, migração interrompida antes do índice, falha de disco mantém `dirty`, segredo e `_HIDDEN` em cada arquivo, grava só a conversa alterada (bytes menores que a linha de base), duas gravações simultâneas de conversas diferentes, os quatro leitores
- [x] 3.17 Rodar os medidores da 3.1 contra o código novo e registrar o antes e o depois no `code-spec.md`

## 4. Fase 4 — C e E

- [x] 4.1 C: `_read` itera `run.events()` e guarda o `offset` do último evento (string opaca) por run; `messages()` deixa de ser usado ali (`sdk_run.py`)
- [x] 4.2 C: gravar `runId` e `offset` em `conversations.json` (`copy_store.py`, `domain.py`); linhas sem `offset` seguem como hoje, sem reanexar
- [x] 4.3 C: `restore` só marca a conversa «a reanexar» (roda antes de `provider` e do gravador; não chama o SDK) e `Runs.reattach()` roda em thread: chama `resume` (o SDK fecha a órfã em `resume`/`send`), obtém a run por `client.get_run(run_id)` e chama `observe(after_offset=...)` uma única vez, por um `_read` que passa pelo mesmo lock de pull por run e pela mesma `_arm`, sem segundo consumidor (`runs.py`, `sdk_run.py`)
- [x] 4.4 C: estado real em vez de `finished` inventado: run terminal reproduz o que faltou e fixa `finished`/`error`/`cancelled`; run órfã vira `cancelled` com nota; Claude mantém o comportamento atual (`runs.py`)
- [x] 4.5 C: testes: reanexa e reproduz o sufixo, estado real, órfã vira `cancelled` com nota, sem `offset` mantém o antigo, e concorrência do lock de pull por run (duas leituras da mesma run nunca coexistem; `observe` não abre segundo consumidor)
- [x] 4.6 C: confirmar com o SDK real se a bridge sobrevive ao reinício, se o `observe` repete texto que o `on_delta` já mostrou, o status de run sem dono (`RUNNING` ou `EXPIRED`), o `observe` de run cloud e se o stream fecha depois do `CancelRun` (ponto a confirmar) — **Testado pela pessoa no editor real em 2026-12-22**, sem achado relatado; o código não mudou.
- [x] 4.7 E: desenhar em `docs/design/editor.html` primeiro «Restore checkpoint» no menu da mensagem do usuário e o estado desabilitado no Cursor com o motivo «O SDK não oferece checkpoint»
- [x] 4.8 E: `enable_file_checkpointing=True` e `extra_args={"replay-user-messages": None}` nas opções da run Claude e `ClaudeSDKClient.rewind_files(user_message_id)` com o uuid da 2.14 (`claude_run.py`) (ponto a confirmar) — **Descartada em 2026-12-22:** o provedor `claude` (claude-agent-sdk) foi descontinuado; ver a change `descontinuar-claude-sdk`.
- [x] 4.9 E: ação `restoreCheckpoint {line}` em `Runs` (o método `Runs.restore` já existe), recusada com run em curso e no Cursor (`runs.py`, `http.py`)
- [x] 4.10 E: `chat.html` com o botão «Restore checkpoint» no Claude e desabilitado com o motivo no Cursor, conforme o desenho
- [x] 4.11 E: testes com o fake: restaura pelo uuid, run em curso recusada, Cursor recusado, linha sem uuid recusada

## 5. Specs e docs

- [x] 5.1 Specs em `openspec/changes/chat-completo/specs/` e sincronizar a principal `openspec/specs/chat-do-editor`: Context Usage honesto, rascunho por aba, editar e reenviar, `/summarize`, checkpoint (Claude), gravação por conversa, payload enxuto
- [x] 5.2 Sincronizar a principal `openspec/specs/run`: offset e reanexar a run, `summarize`, truncar e recomeçar, coalescer, E/S fora da trava
- [x] 5.3 Atualizar `docs/CONVENCOES-APP.md` com o que o código passou a fazer (formato em disco, Context Usage sem constantes, agente novo ao editar)
- [x] 5.4 Atualizar `docs/design/README.md` com os elementos novos de `docs/design/editor.html`

## 6. Revisão e fechamento

- [x] 6.1 Roteiro manual com o SDK real dos pontos a confirmar (1.6 tokens reais, 2.12 tamanho do prompt, 2.14 e 2.15 uuid e fork no Claude, 4.6 bridge e offset, 4.8 `rewind_files`), registrado no `code-spec.md` — **Testado pela pessoa no editor real em 2026-12-22**, sem achado relatado; o código não mudou.
- [x] 6.2 Marcar como pendentes no `code-spec.md` os pontos do roteiro que não puderam ser rodados, com o motivo
- [x] 6.3 `/opsx-review`
- [x] 6.4 Aguardar `testar` (roda `pytest`)
- [x] 6.5 Aguardar `prosseguir` (commita e arquiva)
