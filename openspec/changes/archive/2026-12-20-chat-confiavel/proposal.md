## Why

Na revisão de 2026-12-20 do chat desta cópia contra o do Cursor, o que mais separa os dois é a confiança: quando algo falha aqui, a pessoa não fica sabendo. A run que termina em erro perde o motivo (`sdk_run.py` `_read` troca qualquer exceção por `state="error"` sem texto e nunca lê `run.wait()`, que traz `error_code`, `error_message` e `request_id`). `_call` apaga o tipo do erro do SDK e tudo vira «A run não começou.». A extensão trata qualquer falha de rede como `null`, sem prazo, e a tela fica em «Trabalhando» para sempre com o texto digitado já apagado. Uma chamada ao SDK sem prazo, feita com o lock do listener preso, congela todas as abas e o Parar. Uma bridge que morre nunca volta. Cancelar marca `cancelled` antes de o SDK confirmar.

Rastreio: RF-004, RF-005, RNF-004.

## What Changes

- O fim da run em erro SHALL gravar uma linha visível no fio com o motivo (`error_message`, `error_code`, `request_id` do SDK), persistida com a conversa. A tela mostra esse erro como o Cursor: aviso acima do compositor, com «Tentar de novo» e «Copiar pedido (id)».
- Os erros tipados do SDK (chave inválida, limite de uso com `retry_after`, agente ocupado, rede, prazo) SHALL virar mensagens próprias em `open`, `send`, `steer` e `cancel`, em vez da frase única «A run não começou.». `steer` recusado por limite SHALL dizer que a mensagem não entrou.
- Toda chamada ao SDK SHALL ter prazo. O lock do listener SHALL NOT ficar preso em E/S do SDK, para o Parar e as outras abas responderem com a bridge pendurada.
- A bridge que morreu SHALL ser descartada e relançada. A operação só é repetida quando é segura: `cancel`, ou falha antes de a chamada chegar à bridge. `send`, `steer` e `open`/`resume` tardios não repetem (o SDK local não tem idempotência no `CreateAgent`). Duas abas no mesmo slot SHALL NOT lançar duas bridges.
- Cancelar SHALL esperar o término confirmado pelo SDK antes de marcar `cancelled` e liberar a run. Cancelar SHALL descartar a fila «Na fila» da conversa e marcar isso no fio. O estado por run no `SdkPort` SHALL ser limpo ao terminar ou cancelar.
- A extensão SHALL ter prazo nas requisições, avisar a tela quando a conexão cair (linha «Reconectando…» no fio, como o Cursor) e devolver o texto ao compositor quando o envio não chegou. Parar e responder pergunta que não chegaram SHALL avisar.
- O gravador de conversas SHALL sobreviver a `OSError` (disco cheio, permissão): hoje o erro mata a thread de gravação e sobe até o chat e o cancelar. Passa a registrar no log e tentar de novo.
- Fim de run SHALL ler o estado final de `run.wait()` e não de `run.status` solto.
- O Context Usage SHALL NOT marcar consumo numa conversa sem mensagem: a estimativa é uma base fixa (system prompt, ferramentas, subagents, skills × 800) que hoje aparece já no chat novo (visto em 2026-12-20: ~48,8K / 256K, 19%, com «Conversation 0»). Sem mensagem do usuário o menu diz «Sem uso ainda» e o anel fica vazio. Calibrar as constantes ou usar os tokens reais do SDK continua fora desta change.

## Capabilities

### New Capabilities

_(nenhuma)_

### Modified Capabilities

- `run`: motivo do erro, erros tipados, prazo nas chamadas, bridge relançada, cancelar confirmado, gravador resiliente.
- `chat-do-editor`: aviso de erro acima do compositor como o do Cursor, linha «Reconectando…», texto restaurado quando o envio falha, Context Usage sem número em conversa sem mensagem.

## Impact

- Superfície: `sdk_run.py`, `runs.py`, `http.py`, `copy_store.py`, `chat.py`, `chat.html`, `docs/design/editor.html`, `extension.js`, specs principais `run` e `chat-do-editor`, docs e testes.
- Não muda a API para o celular além do corpo de erro, que passa a trazer a mensagem específica no lugar da frase única. O app `../cloud-agent` só exibe o texto.

## Non-goals

- Eficiência do servidor (cache de markdown por linha, coalescer eventos, payload só com o que mudou, gravar só a conversa alterada). Fica para a change seguinte.
- Reanexar a run depois de reiniciar o processo (`observe(after_offset)`), uso real de tokens e calibrar a estimativa do Context Usage, `summarize()`, `idempotency_key`, saída de shell ao vivo, checkpoint, editar e reenviar, aprovação de comando shell.
- Rascunho por aba, duplo Enter, formulário de perguntas, botão de ir ao fim e atalhos.
- Mudar `CHAT_WAIT` ou o modelo de várias runs da change `chat-cursor-runs-ecra-e-velocidade`.
