# Arquitetura e stack

**Data:** 2026-12-01  
**Estado:** aceite para o primeiro corte  
**Atualizado:** 2026-12-19  
**Decisões:** [ADR-001](adr/ADR-001-processo-python-sdk.md), [ADR-002](adr/ADR-002-rede-e-segredo.md), [ADR-003](adr/ADR-003-tunel-de-saida.md), [ADR-004](adr/ADR-004-aplicativo-unico.md), [ADR-005](adr/ADR-005-claude-agent-sdk.md), [ADR-006](adr/ADR-006-espacos.md), [ADR-007](adr/ADR-007-extensao-claude.md), [ADR-008](adr/ADR-008-descontinuar-provedor-claude.md)

## Peças antes dos espaços

O desenho abaixo é o de antes da change `espacos`: uma cópia, uma janela, e a pasta e a conta trocadas por dentro. A secção [Espaços](#espaços) é o que o código faz hoje e vale onde as duas divergem.

```text
cloud-agent (app Android)
        │
        ├── em casa ─────────► endereço de Cabo e Wi-Fi (aba App)
        └── fora de casa ────► endereço de fora do Túnel (aba App)
                                    │
                                    ▼
workspace-agent (este aplicativo)
        │
        ├── janela Code-OSS e runtime Python no mesmo tempo de vida
        ├── cursor-sdk local; cwd da pasta
        ├── bridge em 127.0.0.1
        ├── túnel de saída, ligado na aba App
        └── dados da janela em editor/
```

O app não importa este código. A janela aberta é o Code-OSS. Ela tem duas metades da mesma largura: a da esquerda troca o painel e a do chat fica. Arquivos e Source Control ocupam essa metade inteira, e abrir um arquivo leva ao Visualizador. Configurações é o último ícone dessa faixa. O runtime continua neste processo: chave, modelo, segredo, túnel, atalho, pastas e a API do celular. A escuta local em `127.0.0.1` serve só a janela: `/editor/*`, `/mcp/retorno` e `/aplicativo/fechar`; a página HTML antiga saiu e `GET /` responde só uma linha. Para subir esta cópia, o caminho está no [README](../README.md).

O desenho acima é o anterior aos espaços. `aplicativo-unico` já juntou a janela e o runtime. `chat-do-editor` pôs o chat nessa metade: as conversas nascidas neste processo, com `steer` enquanto a run corre, `resume` depois que o processo sobe de novo, e `conversations.json` sem a chave. `chat-cursor-runs-ecra-e-velocidade` permite várias runs ao mesmo tempo (cliente por conta+pasta), entrega o ambiente da sessão gráfica aos MCP stdio e alinha chip `/` e links ao Cursor. O ditado e o Voice chat passam por `speech.py` (`POST /editor/transcribe`); o webview do Code-OSS libera `media` e `microphone`. Com a run em curso, `SendOptions.on_delta` empurra texto e pensamento token a token para o fio (e `messages()` não repete o que já veio por delta); `GET /editor/chat?wait=1&rev=…` segura até a porta avisar que o fio mudou e devolve só os blocos do fio que mudaram depois da revisão que o webview mostra; o webview troca só esses blocos. `extensoes-do-editor` pôs a galeria na outra metade: a busca consulta o Open VSX e a cópia fica em `editor/extensions`. O desenho da janela permanece. O celular continua cliente da mesma API. A decisão de um aplicativo está no [ADR-004](adr/ADR-004-aplicativo-unico.md). A worktree do Cursor fica no chat: `worktrees.py` acha os `.git` e o checkout fica fora da pasta principal. A Source Control da faixa é a nativa do Code-OSS. O tema gravado em `editor/User/settings.json` é o que a janela abre. O consumo da conta sai de `usage.py`, lido no serviço do Cursor e mostrado em Detalhes; com os dois bolsos cheios, Auto ainda envia. `revisao-e-melhorias` pôs várias contas de repositório, MCP e plugins na run, as skills ligadas na run e o fio do chat como o Cursor. `skills-na-run` continua a escuta da pergunta no celular. `comandos-do-editor` vem a seguir.

## Espaços

**Estado:** implementado pela change `espacos`, decidida no [ADR-006](adr/ADR-006-espacos.md). O espaço implícito acabou: sem `--espaco <id>` e sem `--inicio`, o processo sai com erro de uso (código 2).

```text
cloud-agent (app Android, sem mudança)
        │  um endereço, um segredo
        ├── em casa ─────────► 0.0.0.0:8765 (Cabo e Wi-Fi, no Início)
        └── fora de casa ────► túnel único (no Início)
                                    │
                                    ▼
guia (python -m workspace_agent.guia, sem janela, um por máquina)
        │  segredo do celular, porta 8765, túnel, lock guia.lock
        │  lê espacos/*/espaco.json e conversations.json (sem chave)
        │  troca o segredo pela credencial interna e encaminha
        ├──────────────► runtime do espaço A (127.0.0.1:porta própria)
        │                   ├── janela Code-OSS, --user-data-dir espacos/A/editor
        │                   ├── cursor-sdk: cwd = raiz principal, dirs = outras
        │                   └── conta fixa, MCP, plugins, repositórios de A
        └──────────────► runtime do espaço B (pode estar sem janela)

Início (atalho geral): janela Code-OSS com user-data-dir próprio
        lista de espaços, Novo, Editar diretórios, lançadores,
        Contas, Dados da versão anterior, Celular (segredo, túnel, cloudflared), Instalar
```

Peças:

- **Espaço.** `espacos/<id>/espaco.json` guarda id, nome, conta, diretórios (o primeiro é a raiz principal) e a cor. Ao lado ficam `conversations.json`, `mcp.json` (servidores e plugins), `plugins/`, `repositorios.json`, `skills.json`, `model.json`, `worktrees/`, o `<nome>.code-workspace` e `editor/`, que é o `--user-data-dir` com `extensions/`. `runtime.json` (modo `0600`) diz a porta local e a credencial do runtime enquanto ele está no ar. `espaco.lock` é o lock do runtime.
- **Da máquina.** `accounts.json` e `browser/<id da conta>/` são compartilhados. Quem grava `accounts.json` segura `accounts.lock`. As skills da máquina e `pessoal/` são lidas por todos os espaços. O guia grava `phone-secret.json`, `guia.json` (porta de controle em `127.0.0.1` e pid) e `guia-credencial.json` (`0600`).
- **Espaço com extensão (ADR-007).** Provedor `claude-extension`: `accounts.json` e `espaco.json` guardam `provider` e, na conta, `configDir` (`default` = `~/.claude`, ou `contas-claude/<id>`, pasta própria `0700` na raiz de dados, ao lado de `accounts.json`; `extension_account.py`). A extensão `Anthropic.claude-code` é instalada por espaço em `espacos/<id>/editor/extensions/` e é o chat (aba do editor travada à direita); a janela leva `CLAUDE_CONFIG_DIR` da conta. O runtime não monta `SdkPort` nem `Runs`: `ExtensionReadOnly` (`extension_runs.py`) lê só `<pasta da conta>/projects/` (`extension_sessions.py`), sem escrever, e responde `409` ao criar, mandar e cancelar.
- **Claude pelo celular ([ADR-011](adr/ADR-011-claude-pelo-celular.md)).** Desligado de fábrica; `claudeNoCelular` em `guia.json`. Conversa fechada ou nova: o runtime abre o binário da extensão por uma run (`claude/phone_process.py`). Conversa aberta: a janela chama o Claude pela ponte (`claude/bridge.py`), e o runtime fala com ela em `espacos/<id>/ponte/<pid>.sock`. O guia encaminha também `GET` e `POST /runs/{agentId}/permissao` (`200` com `id`, `title`, `where`, `preview` e `truncated`, ou `204`; a resposta é `{"id", "allow"}`) e manda `canSend` em `GET /pastas` e `GET /conversas`, só nos espaços Claude.
- **Runtime do espaço.** O mesmo pacote `workspace_agent`, subido com `--espaco <id>`. O escopo é constante: `Runs` recebe o espaço na subida e não lê `folders.json` nem a conta ativa de `accounts.json`. `SdkPort` não guarda conta corrente: cada pedido leva conta, `cwd` e `dirs`. A escuta local continua em `127.0.0.1` e passa a pedir a credencial interna, salvo `/mcp/retorno`. As rotas do celular continuam no mesmo `route()`, servidas pela escuta local sob `/celular/`.
- **Guia.** Um processo Python pequeno. Confere o segredo, resolve o espaço do pedido e encaminha as rotas do celular (as nove de antes e as duas de `/runs/{agentId}/pergunta`) ao runtime do espaço. `GET /pastas` (lista os espaços) e `GET /conversas` são respondidos do disco. Se o espaço está fechado, o guia sobe o runtime sem janela e espera até 10 s (502 se falhar); o runtime sem janela e ocioso desce em 10 min. O guia fica no ar sem janela e não se encerra sozinho. `POST /runs` e `GET /comandos` escolhem o espaço pelo nome; as rotas `/runs/{agentId}/…` pelo índice agente → espaço, montado das conversas gravadas e atualizado a cada 201. `GET /conversas` vem agrupado por espaço. `GET /modelos` responde no guia com a união das listas que cada espaço guardou em `modelos.json`; `POST /modelos` grava a escolha do celular no guia, sem mudar o modelo do editor. O chat novo do celular usa essa escolha se o espaço tem o modelo; o chat existente usa o modelo gravado na conversa.
- **Início.** Janela própria (`--inicio`, `lobby.py`, `editor-extension/telas/inicio/`), uma janela Code-OSS com `--user-data-dir` em `inicio/editor` e a mesma extensão em modo Início. Fala com o guia pela porta de controle, com a credencial interna. Lista e cria espaços, contas (Escolher conta avisa quantas conversas deixam de aparecer; Renomear muda só o nome de exibição), lançadores (o geral e o de cada espaço), a seção Celular e Dados da versão anterior. Abrir um espaço pede ao guia; o guia sobe o runtime do espaço com janela, ou traz a janela que já está aberta.
- **Ciclo de vida.** Qualquer lançador sobe o guia se `guia.lock` estiver livre. O lançador de um espaço pede ao guia para abrir o espaço. Se o runtime do espaço já está no ar com janela, relançar o Code-OSS com o mesmo `--user-data-dir` traz a janela para a frente. Se está sem janela, o runtime abre a janela. Fechar a janela pede o fim só ao runtime daquele espaço. O guia fica até Encerrar o guia.
- **Migração.** Na primeira subida do guia sem `espacos/`, os arquivos antigos da raiz vão para `migracao-<data>/` com `indice.json`. Nenhum espaço nasce sozinho: criar um espaço adota o par (conta, pasta). Descartar dados antigos pede confirmação.
- **Mudanças no editor.** O editor em `.editor/` é o VS Code oficial com as mudanças de `editor/` ([ADR-010](adr/ADR-010-editor-por-mudancas.md)). A janela do Início só aparece inteira por causa delas: `shell.contribution.ts` a mostra em tela cheia, sem as duas metades nem a faixa.

## Camadas

| Camada         | Responsabilidade                                                                                                                                                                                                                                                                |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Domínio        | Espaço, pasta, agente, run, evento. Sem SDK e sem socket                                                                                                                                                                                                                        |
| Aplicação      | Um caso de uso por ação: listar pastas, cadastrar, retirar, gravar chave, apagar chave, listar modelos, gravar a escolha, mostrar segredo, gerar segredo, ligar túnel, desligar túnel, instalar o cloudflared, instalar este computador, criar, acompanhar, continuar, cancelar |
| Adaptador SDK  | `cursor-sdk` com `local` e `cwd`; o provedor é fixo no espaço (ADR-006). Sobe e derruba a bridge                                                                                                                                                                                |
| Adaptador HTTP | Atende o app. Confere o segredo. Não repassa a chave da plataforma                                                                                                                                                                                                              |

### Pastas do código

Cada pasta de `src/workspace_agent/` só importa as que a tabela permite. O teste `tests/test_pastas_do_codigo.py` confere.

| Pasta       | O que tem                                                            | Pode importar                |
| ----------- | -------------------------------------------------------------------- | ---------------------------- |
| `core/`     | Domínio, espaços, pastas, gravação em disco e diário                 | nenhuma                      |
| `tools/`    | Servidores MCP, plugins e galeria de extensões                       | `core`                       |
| `accounts/` | Chaves, logins de linha de comando, consumo e repositórios           | `core`                       |
| `agent/`    | Runs, SDK, chat, comandos, perguntas, terminais, worktrees e modelos | `core`                       |
| `network/`  | Escuta da casa, cifra, contrato do celular, segredo e túnel          | `core`                       |
| `desktop/`  | Janela do editor, atalhos e instalador                               | `core`                       |
| `claude/`   | Espaço com a extensão do Claude: conta, instalação e sessões         | `core`, `tools`, `agent`     |
| `space/`    | O runtime de um espaço: a escuta HTTP e as configurações             | todas acima, menos `desktop` |
| `machine/`  | O que é um por máquina: guia, Início e migração                      | todas acima                  |

Em `space/settings/` há uma classe por aba de Configurações. `space/editor_settings.py` monta o documento e entrega cada ação à aba dela.

As telas do editor ficam em `editor-extension/telas/`, uma pasta para cada, com estrutura, estilo e código em arquivos separados. `telas/comum/` tem as cores dos temas e o que duas telas usam. Os arquivos de uma tela dividem as mesmas variáveis e são carregados na ordem escrita no HTML dela. Só roda código que vem dessa pasta. `tests/test_telas.py` confere.

Na raiz ficam as entradas (`__main__.py`, `guia.py` e `application.py`), que juntam as partes. Há uma exceção conhecida: `core/copy_store.py` chama `tools/mcp_servers.py`.

## Stack

| Camada    | Escolha                                 |
| --------- | --------------------------------------- |
| Linguagem | Python. Pacote `workspace_agent`        |
| SDK       | `cursor-sdk`                            |
| Teste     | pytest, SDK falso, sem rede e sem chave |
| Código    | `src/workspace_agent/` e `tests/`       |

`scripts/instalar` verifica e instala só o que falta (Python, pacotes do sistema com `pkexec`, `.venv`, o editor em `.editor/`, o Node da `.nvmrc` fora do `PATH` da sessão, `pnpm` pelo `corepack`, a compilação, o Electron e os atalhos, com o passo `atalho` que grava o lançador do Início); `scripts/abrir-janela` sem argumento abre o Início e `--espaco <id>` abre um espaço; o botão Instalar da aba Área de trabalho corre o mesmo script com `--app`, que só verifica o que a janela aberta está a usar. `scripts/abrir-janela` abre o aplicativo desta cópia com o Python de `.venv`, grava a saída em `~/.local/share/workspace-agent/abrir-janela.log` sem segredos e notifica quando a janela não abre. O runtime lança `.editor/.build/electron/code-oss` direto, com as variáveis do `code.sh`, sem `node`. A escuta sobe antes da janela. Fechar grava o diretório e encerra a janela e o runtime. Minimizar deixa os dois no ar.
