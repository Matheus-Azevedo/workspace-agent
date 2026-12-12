# Code spec — `chat-do-editor`

Rastreio: tasks `1.1`–`2.1`. Lei visual: `docs/design/editor.html`. ADRs: ADR-001, ADR-002, ADR-004.

## 1. Código atual (lido)

- `src/workspace_agent/runs.py` — `send` responde 409 «Já existe uma run.» quando a run daquele agente está `running`; `create` não olha outra run; `list_conversations` lê só a memória
- `src/workspace_agent/sdk_run.py` — um cliente, `launch_bridge` com o primeiro `cwd`; `pull` espera `messages()` e `wait()` até o fim; não há `steer` nem `AsyncAgent.resume`
- `src/workspace_agent/domain.py` — `RunLine` tem `kind`, `text`, `name`, `state`; `LocalRun` tem agente, run, pasta e linhas
- `src/workspace_agent/copy_store.py` — `conversations.json` na raiz da cópia, sem a chave; o fecho grava o fio que está na memória e, se a memória está vazia, não apaga o arquivo
- `src/workspace_agent/http.py` — o celular usa `GET /conversas`, `POST /runs`, `POST /runs/{agente}` e o cancelamento; a escuta da janela fica em `127.0.0.1` e não tem rota de chat
- `src/workspace_agent/editor_settings.py` — `composer_allowed` lê `limited` e `other` do período; sair deixa o arquivo, apagar filtra a conta
- `src/workspace_agent/models.py` — a escolha fica em `model.json`; Auto é id vazio
- `editor-extension/extension.js` — o chat é `<section aria-label="Chat"></section>`
- `editor-extension/shell.json` — faixa de 48 pixels e os seis painéis, Configurações no fim
- `docs/design/editor.html` — abas, mais antes do relógio Histórico, modos, modelos, aviso com margem `0 14px`, barra do fio em `#79797966` / `#646464b3` / `#bfbfbf66`
- `cursor_sdk` 1.5.3 — `AsyncRun.steer`, `AsyncAgent.resume`, mensagens `thinking`, `task` e `tool_call`; `LocalAgentOptions` não tem modo; `AgentOptions.mode` é `agent` ou `plan`
- `tests/test_run.py` — o follow-up com a run em curso espera 409; o fio de ferramenta compara o JSON sem argumentos
- `tests/test_janela.py` — fechar tira a chave de `conversations.json`; `loja-api` não entra em `extension.js`

## 2. ANTES / DEPOIS

**ANTES (`runs.py`):** outro texto no mesmo agente, com a run em `running`, responde 409 e não chama o adaptador.
**DEPOIS:** esse envio chama `steer` e responde 200. A resposta não é 409. O fio ganha a marca Direcionamento e segue em Trabalhando. Se o adaptador recusar, a resposta é 422 e diz «A mensagem não entrou.» Outro agente não abre. `POST /runs` com alguma run em `running` responde 409 «Já existe uma run.» e não chama `open`. Os dois bolsos esgotados respondem 403 «Não há consumo.» e não chamam `open`.

**ANTES (`sdk_run.py`):** um cliente para o primeiro `cwd`. `pull` só devolve o fio no fim da run.
**DEPOIS:** a ponte de cada par conta e pasta é outra. `pull` devolve o que já chegou e a leitura segue. `resume` usa `AsyncAgent.resume` com o id gravado. Agente ausente vira 404. Uma run que estava em curso não continua `running` depois que o processo morre: a mensagem seguinte chama `resume`. Plan segue como `mode="plan"`. Debug e Ask ficam no botão e na conversa.

**ANTES (`editor-extension`):** a metade do chat está vazia.
**DEPOIS:** `chat.html` repete a metade do desenho. A faixa, as metades, a listagem de Arquivos, as abas de Configurações e `editor.html` não mudam.

**ANTES (`copy_store.py`):** o fecho grava o que está na memória, com a conta ativa.
**DEPOIS:** cada conversa guarda o id do agente, a pasta, a conta em que nasceu e o fio inteiro, inclusive aba fechada. O arquivo não leva chave, segredo nem token. Conversa com `source` `cursor` não entra. Sair não apaga. Apagar tira a conta do disco e da memória.

## 3. Arquivos impactados

| Path                                  | Alteração                                                               |
| ------------------------------------- | ----------------------------------------------------------------------- |
| `src/workspace_agent/chat.py`         | criar — abas, modos, limite, fio, markdown e pergunta, sem SDK          |
| `src/workspace_agent/domain.py`       | editar — conta, aba, modo e detalhe da linha; `AgentGone`               |
| `src/workspace_agent/runs.py`         | editar — steer, resume, segunda run, chat do editor e conversas salvas  |
| `src/workspace_agent/sdk_run.py`      | editar — um cliente por conta e pasta, steer, resume e eventos parciais |
| `src/workspace_agent/copy_store.py`   | editar — gravar e ler o fio sem segredo, sem repor conta apagada        |
| `src/workspace_agent/http.py`         | editar — `GET` e `POST /editor/chat` só em `127.0.0.1`                  |
| `src/workspace_agent/__main__.py`     | editar — restaurar `conversations.json` e ligar o chat à escuta         |
| `editor-extension/chat.html`          | criar — metade do chat                                                  |
| `editor-extension/extension.js`       | editar — a vista do chat fala com `/editor/chat` e abre a citação       |
| `tests/test_chat.py`                  | criar — um teste por cenário                                            |
| `tests/test_run.py`                   | editar — o follow-up em curso passa a esperar o steer                   |
| `docs/design/editor.html`             | não alterar                                                             |
| `editor-extension/shell.json`         | não alterar                                                             |
| `editor-extension/configuracoes.html` | não alterar                                                             |
| `Remote-Agent/code-oss`               | não alterar                                                             |

`extensoes-do-editor`, `skills-na-run` e `comandos-do-editor` não entram. A escuta que entrega a pergunta ao celular não ganha rota.

## 4. Testes

| Task | Setup                                                  | Ação                                 | Esperado                                                                                                                                                                              |
| ---- | ------------------------------------------------------ | ------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1  | chat.html                                              | ler a faixa do chat                  | o mais vem antes do botão Histórico                                                                                                                                                   |
| 1.2  | documento do chat                                      | pedir os modos                       | o menu tem Agente, Plan, Debug e Ask; a escolha troca o nome do botão                                                                                                                 |
| 1.2  | run em curso                                           | enviar outro texto na mesma conversa | steer; marca Direcionamento; status segue running; `open` não é chamado de novo; a resposta não é 409                                                                                 |
| 1.2  | steer recusado                                         | enviar outro texto                   | o texto diz que a mensagem não entrou; outro agente não abre                                                                                                                          |
| 1.2  | pull devolve texto com a run ainda em curso            | acompanhar                           | o fio já mostra esse texto                                                                                                                                                            |
| 1.2  | run em curso                                           | ler o fio e parar                    | cabeçalho Trabalhando, passo atual e texto; depois do cancelamento o botão volta a Enviar                                                                                             |
| 1.2  | período com os outros modelos em 100% e modelo nomeado | abrir o chat e enviar                | o modelo vai para o Composer; o aviso é o do limite; Mais uso aponta para `https://cursor.com/dashboard?tab=spending`; o aviso e o compositor recuam 14px; dispensar deixa o Composer |
| 1.2  | Auto, Composer e os outros em 100%                     | enviar com modelo nomeado            | a resposta diz que não há consumo; `open` não é chamado                                                                                                                               |
| 1.2  | lista da conta                                         | pedir o modelo                       | há busca «Buscar modelos...», Auto e o modelo marcado com os parâmetros                                                                                                               |
| 1.2  | outra run já em curso                                  | `POST /runs`                         | 409 «Já existe uma run.»; `open` não é chamado de novo                                                                                                                                |
| 1.3  | aba fechada no histórico                               | reabrir                              | a aba volta com o mesmo fio                                                                                                                                                           |
| 1.4  | fechar com conversa                                    | ler `conversations.json`             | id do agente, pasta, conta e fio; a chave não está; o arquivo não está em `editor/`                                                                                                   |
| 1.4  | duas contas                                            | abrir uma run em cada pasta          | cada uma pede um cliente com a sua conta e a sua pasta                                                                                                                                |
| 1.5  | conversa gravada e processo novo                       | o celular lista e manda outro texto  | o id é o do arquivo; `resume` é chamado; `open` não é                                                                                                                                 |
| 1.5  | o SDK não acha o agente                                | continuar                            | 404; outro agente não abre                                                                                                                                                            |
| 1.5  | arquivo com `source` cursor                            | listar                               | essa conversa não entra                                                                                                                                                               |
| 1.6  | markdown do health check e um plano                    | apresentar o fio                     | há lista, tabela, bloco e o botão Construir                                                                                                                                           |
| 1.6  | pergunta com alternativas                              | Continuar                            | o fio mostra a alternativa escolhida                                                                                                                                                  |
| 1.6  | chat.html                                              | ler a barra                          | 10px, sem trilho, polegar `#79797966`, `#646464b3` e `#bfbfbf66`                                                                                                                      |
| 1.7  | duas pastas                                            | trocar a pasta                       | as abas e o histórico passam a ser os da pasta nova; a anterior continua na memória                                                                                                   |
| 1.7  | duas contas ligadas                                    | ativar a outra                       | as abas e o histórico passam a ser os dessa conta na pasta aberta; a primeira continua em `accounts.json`                                                                             |
| 1.7  | pasta e conta atuais                                   | novo chat                            | a conversa nasce com essa pasta e essa conta                                                                                                                                          |
| 1.7  | conversas das duas contas                              | sair da pessoal                      | a conta sai da lista; o disco conserva as conversas, e as da outra conta também; entrar de novo devolve as da pessoal                                                                 |
| 2.1  | rotas                                                  | ler `http.py`                        | não há entrega da pergunta ao celular                                                                                                                                                 |

## 5. Riscos

- `pull` que esperava o fim da run passa a devolver o que já chegou. O teste usa o adaptador falso, que continua devolvendo o lote inteiro numa chamada.
- Gravar de novo não recria conversa de conta já apagada: apagar tira da memória e do arquivo antes do fecho.
- A chave não entra no JSON, no log nem na resposta do chat. A rota `/editor/chat` só existe na escuta em `127.0.0.1`.

## 6. TBD

- nenhum
