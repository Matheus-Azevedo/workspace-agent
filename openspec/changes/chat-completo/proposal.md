## Why

A `chat-confiavel` (PR #30) fechou a confiança do chat e deixou de fora, de propósito, o que faltava para ele ficar completo (Non-goals do `proposal.md` dela). O que mais pesa:

- **Context Usage inventado.** No chat do Workspace com a conta do Cursor, o anel marcava ~48,8K / 256K (19%) num chat novo, com Skills 40K, Tool definitions 4,5K, Subagents 1,4K e Rules 2,2K. `context_usage` (`chat.py:350-359`) soma constantes (system 690, ferramentas 4.500, subagents 1.400, MCP × 180 + 7.500) e estimativas (skills × 800). A `chat-confiavel` só escondeu o número em conversa sem mensagem do usuário. O SDK Python não informa janela nem ocupação (só gasto, `TokenUsage`, que soma os passos do turno). O Cursor real mostra o número do servidor (`tokenDetails`: `used_tokens`, `max_tokens`) ou nada.
- **Eficiência.** O servidor refaz o fio inteiro a cada acordada do long-poll, e cada delta do stream acorda todos. `conversations.json` é relido e regravado por inteiro a cada mudança. `editor_document` faz E/S de disco (comandos `/`, regras) com a trava `_state` presa.
- **Falta o que o chat do Cursor tem:** rascunho por aba (hoje o texto digitado vaza para a outra aba ao trocar de aba), editar e reenviar uma mensagem, resumir a conversa, checkpoint, e reanexar a run depois de reiniciar o processo (hoje o `restore` troca `running` por `finished` sem saber o estado real).

Rastreio: RF-004, RF-005, RNF-004.

## What Changes

Uma change, quatro fases (cada uma fecha a sua parte do `tasks.md`).

**Fase 1 — A e G**

- **A.** O Context Usage SHALL mostrar só o que dá para contar com fonte, com «~»: Conversation, Rules e Skills pelo texto realmente enviado na run (chars/4, o mesmo fallback que o Cursor usa quando falta `estimatedTokens`). System prompt, Tool definitions e Subagents SHALL deixar de ter constante: sem fonte, a linha não aparece. Sem limite do modelo (parâmetro `context`), o menu mostra tokens sem percentual, em vez de dividir por 256K. A linha «Summarized conversation» passa a vir do resumo real (fase 2). Uma tarefa isolada, marcada «ponto a confirmar», usa os tokens reais do SDK se o `run.conversation()` (ou a bridge) entregar `tokenDetails`; sem isso, nada muda. No espaço Claude o menu continua sem número.
- **G.** Cada aba SHALL guardar o texto digitado e não enviado, no webview (`getState/setState`), com debounce. Nada vai ao backend, ao celular nem aos logs. Corrige o vazamento do texto entre abas.

**Fase 2 — D e F**

- **D.** `summarize()` do SDK (só agente local): comando `/summarize` e `/compact` e item «Summarize» no menu `/`, como o Cursor. A linha «Summarized conversation» do Context Usage passa a ter o tamanho do texto-resumo.
- **F.** Editar e reenviar. A mensagem do usuário ganha «Editar», com edição no lugar do balão (como o Cursor: «Edit message...»); enviar **trunca** o fio a partir dela e a run recomeça com o texto editado. Bloqueado com run em curso. No espaço Claude: `resume` + `fork_session` + `resume_session_at` (ponto a confirmar). No Cursor local o SDK não tem rewind: a conversa passa a um agente novo, semeado com o fio truncado (o `agentId` muda, a aba e o histórico seguem a conversa) — ver design, decisão 5.

**Fase 3 — B**

- Cache por linha no `thread_view`, coalescer o acordar do `chat_wait`, tirar da trava `_state` a E/S de `editor_document`, mandar no payload só os campos de topo que mudaram, e gravar só a conversa alterada.

**Fase 4 — C e E** (dependem do SDK real, isoladas em tarefas próprias para o resto não esperar)

- **C.** Guardar o offset de cada evento (`run.events()` em vez de `messages()`) e, ao subir o processo, reanexar a run com `run.observe(after_offset=...)`. O SDK fecha como órfã a run local cujo processo dono morreu; então o ganho garantido é o estado final real e o que faltava do log, não continuar uma run viva.
- **E.** Checkpoint só no espaço Claude (`enable_file_checkpointing` + `rewind_files`), «ponto a confirmar». O SDK Cursor não tem API pública de checkpoint; no Cursor o botão fica desabilitado com o motivo.

## Capabilities

### New Capabilities

_(nenhuma)_

### Modified Capabilities

- `chat-do-editor`: Context Usage honesto, rascunho por aba, editar e reenviar, `/summarize`, checkpoint (Claude), gravação por conversa e payload enxuto.
- `run`: offset e reanexar a run, `summarize`, truncar e recomeçar, coalescer, E/S fora da trava.

## Impact

- Superfície: `chat.py`, `runs.py`, `sdk_run.py`, `claude_run.py`, `http.py`, `copy_store.py`, `domain.py`, `__main__.py` (`context_bits`), `chat.html`, `extension.js`, `docs/design/editor.html`, specs `chat-do-editor` e `run`, docs e testes. `tests/fake_sdk.py` ganha `usage`, `events`/`observe`, `get_run`, `summarize` e checkpoint.
- Formato em disco: a gravação por conversa muda `espacos/<id>/conversations.json` (leitores: `Runs.restore`, `guide.py`, `lobby.py`, `migration.py`); arquivo antigo continua válido.
- Para o celular: o `agentId` de uma conversa editada no Cursor local muda; o corpo da API não muda.

## Non-goals

- `idempotency_key`, saída de shell ao vivo, aprovação de comando shell, duplo Enter, formulário de perguntas, botão de ir ao fim e atalhos (Non-goals herdados da `chat-confiavel`).
- O modelo de várias runs da change `chat-cursor-runs-ecra-e-velocidade`.
- Armazém customizado (`store_handler`) para checkpoint no Cursor.
- Truncar com rewind real no Cursor local (o SDK não oferece).
- Pareamento do Remote Control, o spike 1.5 da `claude-na-run` e a change do cloud-agent (issue #22).
- Desfazer o que a `chat-confiavel` decidiu: trava própria em `Runs` (`_State`, `_io`, `_inflight`, `_cancelling`, lock de pull por run), cancelar só confirmado, prazos (a extensão sempre maior), aviso comum de erro e limite acima do compositor.
