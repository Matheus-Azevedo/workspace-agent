# Desenho

## Configurações

| Módulo em `space/settings/`                                                                         | O que tem                                                                                            |
| --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `context.py`                                                                                        | O que as abas compartilham: raízes, conta, avisos e o que o runtime liga; e o `mcp.json` com a trava |
| `accounts.py`, `repositories.py`, `servers.py`, `plugins.py`, `skills.py`, `themes.py`, `claude.py` | Uma aba cada                                                                                         |
| `texts.py`                                                                                          | Textos e listas fixas                                                                                |

- Os métodos foram movidos sem reescrita; mudaram só o endereço do que usam.
- Cada aba guarda o próprio estado. Plugins depende de servidores, porque instalar um plugin cadastra e confere os servidores dele. As outras não se conhecem.
- O runtime continua ligando as portas em `EditorSettings`, que as repassa ao contexto. Assim `http.py` e `__main__.py` não mudam.
- Nos testes, só mudou o endereço de métodos internos. Nenhuma conferência mudou.

## Runs

Eram 96 métodos sobre uma trava só (`_State`). Quem entra pela porta pública trava; quem chama o SDK solta a trava em volta da chamada e, ao voltar, confere de novo o estado. O risco da divisão não é o tamanho, é perder essa regra.

### Partes

Linhas contadas depois da divisão. Cada parte só usa as de cima dela.

| Módulo em `agent/`   | Classe           | O que faz                                                           | Linhas |
| -------------------- | ---------------- | ------------------------------------------------------------------- | ------ |
| `run_types.py`       | tipos            | O que as partes e a porta do SDK dividem: pedido, resposta e frases | 84     |
| `transcript.py`      | funções          | Montar e juntar as linhas do fio, sem estado                        | 296    |
| `run_state.py`       | `RunState`       | A trava, o quadro, os avisos de mudança e quem está ocupado         | 95     |
| `run_roots.py`       | `RunRoots`       | Diretórios do espaço e checkouts abertos                            | 66     |
| `context_sources.py` | `ContextSources` | Skills, regras, modelos e consumo lidos do disco e da rede          | 138    |
| `chat_tabs.py`       | `ChatTabs`       | Conversa em foco, abrir e fechar abas, avisos da tela               | 123    |
| `model_choice.py`    | `ModelChoice`    | Modelo, parâmetros e o aviso de troca                               | 136    |
| `run_questions.py`   | `RunQuestions`   | Perguntas do agente e o registro da resposta                        | 84     |
| `conversations.py`   | `Conversations`  | Criar, enviar, puxar a resposta, fila, direcionar e cancelar        | 631    |
| `rewrite.py`         | `Rewriter`       | Editar um pedido e resumir a conversa                               | 204    |
| `reattach.py`        | `Reattacher`     | Retomar as runs quando o processo sobe                              | 187    |
| `editor_chat.py`     | `EditorChat`     | O documento do chat do editor, as ações dele, worktree e terminais  | 588    |
| `runs.py`            | `Runs`           | A porta pública: trava e entrega                                    | 263    |

`Conversations` continua grande de propósito. Puxar a resposta esvazia a fila, a fila continua a conversa e continuar volta a puxar: separar isso espalharia um ciclo por três arquivos.

### Regras

1. **Só `Runs` trava.** As partes partem do princípio de que o estado já está travado. Nenhuma cria outra trava sobre o quadro.
2. **Só `RunState.io()` solta**, sempre em volta de uma chamada ao SDK, como hoje.
3. **`ContextSources` mantém a trava própria**, que nunca é pedida com o SDK em curso. A ordem é sempre a do estado antes da dela.
4. **Os métodos são movidos, não reescritos.** O que parecer errado no caminho vira anotação, não correção junto.
5. **As portas ligadas de fora** (`on_lines`, `on_settled`, `read_models`…) continuam em `Runs`, repassadas, como em `EditorSettings`.

### Ordem

Um commit por passo, cada um com a suíte completa, do mais seguro ao mais delicado:

1. `transcript` e os tipos (`RunRequest`, `Opened`, `Outcome`).
2. `RunState`, `RunRoots` e `ContextSources`.
3. `ChatTabs`, `ModelChoice` e `RunQuestions`.
4. `EditorChat`.
5. `Conversations`, `Rewriter` e `Reattacher`.

Dá para parar depois de qualquer passo com o programa inteiro.

### Conferência a mais

A suíte já cobre envio repetido, cancelamento, fila, retomada e bridge pendurada. Entram dois testes:

- Um lê o código e falha se uma parte travar o estado por conta própria.
- Outro põe várias conversas enviando, cancelando e lendo o documento ao mesmo tempo, com o SDK falso lento, e falha se algo travar ou misturar linhas. Ele é escrito **antes** da divisão e tem de passar com o código de hoje.

Depois do passo 5, uma run de verdade no computador, quando o limite do Cursor voltar em 2 de janeiro.

### Achado na divisão, corrigido depois

- **Fila parada.** Se a run acabava enquanto um direcionamento estava em curso, os pedidos «Na fila» só saíam no próximo envio, porque `_steer` soltava a fila apenas quando o SDK respondia `followup`. Já era assim antes da divisão; o teste de várias conversas achou. Agora `Conversations` solta a fila depois do direcionar, aceito ou não.
