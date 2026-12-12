# Code spec — `aplicativo-unico`

Rastreio: tasks `1.1`–`2.1`. Lei visual: `docs/design/editor.html`. Decisão: ADR-004.

## 1. Código atual (lido)

- `scripts/abrir-janela` — sobe `python -m workspace_agent` e, se a porta `8765` já for deste processo, encerra esse processo antes
- `src/workspace_agent/__main__.py` — sobe a escuta e depois lança a janela; `stop` grava a cópia e encerra a escuta
- `src/workspace_agent/window.py` — procura `code-oss` e lança com `--wait`, `--user-data-dir` e `--extensionDevelopmentPath`
- `src/workspace_agent/shortcut.py` — o atalho da área de trabalho executa `scripts/abrir-janela`
- `src/workspace_agent/sdk_run.py` — `cursor_sdk` com `LocalAgentOptions(cwd=...)`; o import do SDK só ocorre ao abrir uma run
- `src/workspace_agent/http.py` — a escuta da janela fica em `127.0.0.1`; a do celular confere o segredo e não devolve a chave
- `src/workspace_agent/tunnel.py` — o túnel aponta para `http://127.0.0.1`
- `src/workspace_agent/copy_store.py` — `persist_copy` grava o diretório desta cópia ao fechar
- `src/workspace_agent/editor_shell.py` — minimizar e fechar são o estado da casca; a faixa vem de `editor-extension/shell.json`
- `editor-extension/extension.js` — ativa a casca; `deactivate` está vazio e não sobe o runtime
- `editor-extension/shell.json` — faixa de 48 pixels e Configurações no último painel
- `docs/design/editor.html` — a grade é `48px` e duas metades; Configurações é o último item da faixa
- `pyproject.toml` — a única dependência de runtime é `cursor-sdk`
- `tests/test_processo.py` — abrir o `code-oss` e a escuta em loopback já têm teste, sem o tempo de vida único
- `tests/test_run.py` — a run de teste usa uma porta falsa; o domínio não importa o SDK
- `tests/test_celular.py` — pedido sem segredo já é recusado

## 2. ANTES / DEPOIS

**ANTES (`scripts/abrir-janela` e `__main__.py`):** a pessoa sobe o processo Python e esse processo lança o `code-oss`. Fechar a janela encerra o processo porque o pai observa o filho. Minimizar não encerra, porque o processo do `code-oss` continua.
**DEPOIS:** o que a pessoa abre é um aplicativo. A escuta sobe antes de a janela ser lançada. Os dois ficam no mesmo tempo de vida. Minimizar deixa os dois no ar. Fechar grava o diretório desta cópia e encerra a janela e o runtime. Se a janela abrir sem esse lançador, a extensão sobe o runtime com `WORKSPACE_AGENT_JOINED=1` e, ao sair, pede `POST /aplicativo/fechar` na escuta em `127.0.0.1`. Não lança uma segunda janela.

**ANTES (`sdk_run.py`):** a run já usa `cursor-sdk` e runtime local.
**DEPOIS:** continua assim. Não entra outro SDK. A bridge não ganha endereço público. O túnel continua em `127.0.0.1`.

**ANTES (`editor.html`, `shell.json`, abas de Configurações):** o desenho já está fechado.
**DEPOIS:** nenhum desses arquivos muda.

## 3. Arquivos impactados

| Path                                 | Alteração                                                                     |
| ------------------------------------ | ----------------------------------------------------------------------------- |
| `src/workspace_agent/application.py` | criar — abrir, minimizar e fechar o aplicativo                                |
| `src/workspace_agent/__main__.py`    | editar — o arranque passa pelo aplicativo; a escuta sobe antes da janela      |
| `src/workspace_agent/http.py`        | editar — `POST /aplicativo/fechar` só na escuta em `127.0.0.1`                |
| `src/workspace_agent/sdk_run.py`     | editar — nome do SDK e do runtime local, sem outro adaptador                  |
| `src/workspace_agent/shortcut.py`    | editar — o comentário do atalho diz que abre o aplicativo                     |
| `editor-extension/extension.js`      | editar — sobe o runtime se a janela abriu sozinha; fechar pede o encerramento |
| `scripts/abrir-janela`               | editar — o comentário descreve o aplicativo                                   |
| `tests/test_aplicativo.py`           | criar — um teste por cenário                                                  |
| `docs/design/editor.html`            | não alterar                                                                   |
| `editor-extension/shell.json`        | não alterar                                                                   |
| `Remote-Agent/code-oss`              | não alterar; os gits continuam separados                                      |

`chat-do-editor`, `extensoes-do-editor`, `skills-na-run` e `comandos-do-editor` não entram aqui.

## 4. Testes

| Task | Setup                          | Ação                                         | Esperado                                                                        |
| ---- | ------------------------------ | -------------------------------------------- | ------------------------------------------------------------------------------- |
| 1.1  | `code-oss` encontrado          | abrir o aplicativo                           | a escuta responde antes de o lançamento da janela voltar; os dois ficam no ar   |
| 1.1  | janela já aberta, `joined`     | abrir o runtime                              | não lança outra janela; a escuta responde                                       |
| 1.1  | pasta cadastrada e porta falsa | pedir uma run com o segredo                  | `cwd` é a pasta; `cloud` fica vazio; a dependência de runtime é só `cursor-sdk` |
| 1.2  | aplicativo aberto              | minimizar                                    | a escuta do celular continua; a janela não foi encerrada                        |
| 1.2  | aplicativo aberto              | fechar                                       | `model.json` existe na cópia; a janela e a escuta encerram                      |
| 1.3  | chave gravada                  | `GET /pastas` com o segredo                  | 200; a resposta e o log não trazem a chave                                      |
| 1.3  | mesmo aplicativo               | a mesma rota sem o segredo                   | 401                                                                             |
| 1.3  | —                              | ler o endereço da escuta da janela e o túnel | `127.0.0.1`                                                                     |
| 1.4  | —                              | ler o contrato da casca                      | faixa 48, Configurações no último painel, sem painel novo                       |
| 2.1  | os cenários acima              | o arquivo de teste                           | cada WHEN/THEN desta change tem uma asserção                                    |

## 5. Riscos

- Se a extensão e o lançador subirem os dois o runtime, a porta `8765` fica duplicada. O lançador grava `WORKSPACE_AGENT_LISTENER` no processo da janela, e a extensão não sobe outro runtime quando essa variável existe.
- `POST /aplicativo/fechar` só existe na escuta em `127.0.0.1`. A escuta do celular não ganha essa rota. A resposta não leva a chave.
- Minimizar não chama `deactivate`. O processo da janela continua e o runtime fica.

## 6. TBD

- nenhum
