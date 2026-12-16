## Context

O código de hoje é uma cópia com uma janela. Os pontos que esta change desfaz, lidos em 2026-12-16:

- **Escopo global.** `Runs.scope()` (`src/workspace_agent/runs.py:494-502`) devolve a pasta de `catalog.chosen` e a conta de `read_account`, que é `existing_active_id(accounts.json)` (`src/workspace_agent/__main__.py:101`). `scope()` é chamada em `runs.py:337, 505, 522, 787, 805, 819, 824, 831, 882, 1020, 1090`. Há 27 leituras de conta ativa em `copy_store.py`, `keys.py` e `__main__.py`, mais `EditorSettings._active_id` (`editor_settings.py:628`), que alimenta `_mine` (`editor_settings.py:795-797`) em MCP, plugins e repositórios.
- **Raiz única.** `EditorSettings` usa `keys.path.parent` como raiz de tudo (`http.py:401-404`): `mcp.json`, `repositorios.json`, `skills.json`, `plugins/`, `pessoal/`, `browser/`, `worktrees/`. O `--user-data-dir` é `data_home()/editor` (`window.py:28-29`) e `workspace-agent-listener.json` fica nele (`__main__.py:224`; `editor-extension/extension.js:372`).
- **Porta fixa.** `HomeListener` liga `0.0.0.0:8765` (`http.py:42`, `__main__.py:91`). Se o bind falha, `home_listener` vira `None` sem aviso (`__main__.py:140-141`). `scripts/abrir-janela:34-51` mata o `workspace_agent` que estiver na 8765: um segundo atalho derruba o primeiro.
- **Escuta local sem credencial.** `Listener` liga `127.0.0.1:0` (`http.py:409`) e não confere nada: `/aplicativo/fechar` (`http.py:687`) e `POST /editor/chat` (`http.py:693`) aceitam qualquer processo local.
- **Gravação só ao fechar.** `persist_copy` (`copy_store.py:436-456`) só corre em `stop` (`__main__.py:269-286`). `_write_conversations` (`copy_store.py:410-433`) lê o arquivo, junta e regrava. Uma queda perde o que não foi gravado.
- **SDK.** `SdkPort` já abre uma ponte por par (conta, `cwd`) (`sdk_run.py:25-26, 313-318, 360-373`), mas guarda `_current` (`sdk_run.py:191-210`, atualizado em `_send`, `sdk_run.py:448-450`). `_open` e `_resume` passam só `LocalAgentOptions(cwd=…)` (`sdk_run.py:417-423, 472-478`).
- **Extensão.** «Selecionar pasta» chama `vscode.openFolder` na mesma janela (`extension.js:132-141`). `startRuntime` sobe o runtime com `WORKSPACE_AGENT_JOINED=1` quando a janela não veio do lançador (`extension.js:385-401`). `askRuntimeToStop` posta `/aplicativo/fechar` (`extension.js:403-420`), chamado em `deactivate` (`extension.js:507-509`).
- **Atalho.** `shortcut.py:113-126` grava `Name=workspace-agent`, `Exec=scripts/abrir-janela` e `StartupWMClass=code-oss`.

Dados reais desta máquina, contados sem abrir segredo: 6 pastas, 2 contas, 12 conversas em 3 pares (pasta, conta), 3 servidores MCP, 3 plugins, 1 token de repositório.

O contrato do celular está todo em `cloud-agent/.../data/api/FoldersResponse.kt` (`FoldersClient`): `GET /pastas`, `GET /conversas`, `GET /comandos?pasta=`, `POST /runs`, `GET /runs/{a}/{r}`, `POST /runs/{a}`, `POST /runs/{a}/{r}/cancel`, `GET /modelos`, `POST /modelos`. Segredo em `Authorization: Bearer`. O app descarta pasta com `name` ou `path` vazio e conversa com `agentId`, `runId` ou `folder` vazio. Ele guarda uma máquina só (`FileMachineStore`). MeClient, CreateClient, RunClient e AgentsClient falam com `api.cursor.com`, não com este processo.

## Goals / Non-Goals

**Goals:**

- Espaços isolados, com conta fixa e várias raízes, abertos por atalho.
- Várias janelas ao mesmo tempo, uma por espaço, sem disputa de dados.
- Um endereço e um segredo para o celular, com todos os espaços, abertos ou fechados.
- Contrato do celular idêntico.
- Nada perdido na migração.

**Non-Goals:**

- Mudar o Android ou o fork do Code-OSS.
- Trocar de conta dentro de um espaço.
- Remote Control.

## Decisions

### D1 — Modelo de espaço

`Space(id, name, account, folders: tuple[Folder, …], color)` no domínio, sem disco e sem socket. `folders[0]` é a raiz principal. O `id` nasce do nome em minúsculas com `-`, com sufixo se repetir, e não muda depois; o nome pode mudar. O nome é único entre espaços e não pode ser vazio. Um espaço tem pelo menos um diretório; nome de diretório único dentro do espaço; caminho absoluto. O mesmo diretório pode estar em dois espaços (as worktrees ficam em `espacos/<id>/worktrees/`, então não colidem). Gravado em `espacos/<id>/espaco.json`, um arquivo por espaço, para dois processos não regravarem a lista inteira.

### D2 — Dados isolados e compartilhados

| Fica no espaço (`espacos/<id>/`)                                                                                                                                                                                                                              | Fica na máquina                                                                                                                                                                                              |
| ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `conversations.json`, `mcp.json` (servidores e plugins), `plugins/`, `repositorios.json`, `skills.json`, `model.json`, `modelos.json`, `worktrees/`, `editor/` (com `extensions/`), `<nome>.code-workspace`, `runtime.json`, `espaco.lock`, `logs` do runtime | `accounts.json`, `browser/<id da conta>/`, skills da máquina (`~/.cursor/skills-cursor`, `~/.cursor/plugins/cache`, `~/.agents/skills`), `pessoal/`, `phone-secret.json`, arquivos do guia, `inicio/editor/` |

`EditorSettings` passa a receber duas raízes: a do espaço (MCP, plugins, repositórios, skills ligadas, worktrees, editor) e a da máquina (contas, `browser/`, `pessoal/`). `_mine` (`editor_settings.py:795`) deixa de olhar a conta ativa: dentro do espaço tudo é do espaço. O campo `account` continua gravado em cada item, para a migração e para recusar um item de outra conta. As skills dos plugins (`_plugin_skills`, `editor_settings.py:1291`) leem os plugins do espaço, então seguem o plugin.

`skills.json` fica no espaço: ligar e desligar uma skill da máquina vale só ali. `pessoal/` é da pessoa e não se repete por espaço. `browser/<id>/` continua por conta: entra-se uma vez e vários espaços da mesma conta usam o login.

`accounts.json` passa a ter vários escritores (Início e o Trocar de cada espaço). Toda gravação segura `accounts.lock` (`fcntl.flock`) em volta do ler-alterar-gravar. O campo `active` continua gravado para compatibilidade e deixa de ser lido pelo runtime.

### D3 — Escopo constante por processo

O runtime sobe com `python -m workspace_agent --espaco <id>`. `start()` (`__main__.py:62`) lê `espaco.json` uma vez e entrega a `Runs` um `Scope(space_id, space_name, account, roots)` imutável. `Runs.scope()` devolve esse valor. `read_account` sai. O `folder` das conversas passa a ser o nome do espaço; uma conversa grava também `cwd` e `dirs` com que nasceu. `SdkPort._current` sai; o slot continua `(conta, cwd)` e cada chamada leva o slot explícito. Mudar os diretórios no Início reinicia o runtime do espaço se não houver run em curso; senão a mudança vale na subida seguinte e o Início diz isso.

### D4 — Várias raízes (ponto A)

Verificado no `cursor-sdk` 1.5.3 instalado: `LocalAgentOptions` tem `cwd` e `dirs` (`cursor_sdk/types.py:622-659`). `to_json` manda `{"cwd": [a], "dirs": [b, c]}`. `cwd` com mais de um caminho é recusado com «use local.dirs for multi-root workspaces» (`types.py:1006-1014`). A ponte junta `[cwd, …dirs]` sem repetição em `workspaceRoots`, que alimenta regras `.cursor/rules`, skills do projeto e o contexto do pedido de todas as raízes. O `--workspace` de `launch_bridge` continua um caminho só e escopa o armazém local do agente (`~/.cursor/sdk-agent-store/<sha256(workspace)>`).

Decisão: `RunRequest` ganha `dirs`. A run abre com `cwd` = raiz principal (ou o checkout dela) e `dirs` = os outros diretórios (ou os checkouts deles). A ponte continua uma por `(conta, cwd)`. A conversa grava o `cwd` em que nasceu e retoma nele, porque o armazém do agente é escopado por esse caminho: reordenar as raízes não quebra a retomada.

Descartados: pasta do espaço com links simbólicos (o agente vê caminhos que não existem para o git e para o editor; regras e `.git` ficam ambíguos); uma run por diretório (o pedido da pessoa cruza repositórios).

Também com várias raízes:

- **Editor.** O espaço grava `espacos/<id>/<nome>.code-workspace` com `folders` = diretórios, e a janela abre esse arquivo. Verificado no spike: o Code-OSS abre o `.code-workspace` passado na linha de comando como workspace de várias raízes.
- **Worktrees.** `Worktrees.discover(folder)` (`worktrees.py:48-81`) já acha vários `.git` sob uma pasta. Passa a percorrer cada raiz. `/worktree nome` escolhe entre os repositórios de todas as raízes; o checkout substitui só aquela raiz na lista `[cwd, …dirs]`. `_checkout` deixa de ser por nome de pasta e passa a ser por caminho de repositório.
- **Regras e comandos.** `_context_bits` (`__main__.py:184-211`) soma `.cursor/rules` de cada raiz. `listed_commands` e `expand_command` (`commands.py:43-56, 160`) recebem a lista de raízes; o desempate por subprojeto que já existe (`_dedupe_names`) resolve nomes repetidos.
- **Celular.** `GET /pastas` lista cada espaço com `name` = nome do espaço e `path` = raiz principal. `POST /runs` com `folder` = nome do espaço abre a run no espaço inteiro. `GET /comandos?pasta=<nome do espaço>` junta os comandos de todas as raízes.
- **Pendente de verificação manual:** se o sandbox do SDK deixa escrever em `dirs`. Hoje o projeto não liga `sandbox_options`, então as ferramentas alcançam caminhos absolutos. A tarefa 2.9 é o spike manual com chave.

### D5 — Início e lançadores

Fluxo que a pessoa vê: o atalho geral da Área de trabalho, que hoje abre o editor, passa a abrir o Início, um modal com a lista de espaços e o formulário Novo (nome, conta, diretórios). Criar espaço grava o espaço e, na mesma ação, o lançador dele na Área de trabalho e no menu. Esse lançador abre o editor direto com aquela conta e aqueles diretórios, sem passar pelo modal. Abrir, no modal, abre um espaço que já existe.

O Início é uma janela Code-OSS com `--user-data-dir` em `inicio/editor` e a mesma extensão, que, sem espaço no ambiente, mostra só o webview do Início ocupando a janela. Assim não entra biblioteca de interface nova e o visual é o mesmo do produto. Abrir um espaço pede ao guia e fecha o Início.

Lançadores (`shortcut.py`): o geral `workspace-agent.desktop` (`Exec=scripts/abrir-janela`, `Comment=Abre o Início do workspace-agent`) abre o Início. O de um espaço é `workspace-agent-<id>.desktop`, `Name=<nome do espaço>`, `Exec=scripts/abrir-janela --espaco <id>`, gravado por Criar espaço. Os dois vão à Área de trabalho e a `~/.local/share/applications`, marcados como confiáveis como hoje (`_trust`, `shortcut.py:129-139`). Se o ambiente não marcar o lançador como confiável, o espaço é criado mesmo assim e o Início diz isso, como hoje `untrusted` (`shortcut.py:17`). Recriar atalho grava de novo o lançador apagado. Renomear o espaço regrava o lançador; apagar o espaço o remove das duas pastas.

Identificação: o título nativo da janela usa `window.title` com o nome do espaço. A barra do fork desenha `nameShort` e o nome do workspace (`titlebarPart.ts:512-525`), que é o nome do `.code-workspace`, ou seja, o nome do espaço. A cor vai em `titleBar.activeBackground` do `settings.json` do espaço. Cuidado verificado: `_scoped_colors` (`copy_store.py:291-298`) tira do topo as chaves de `dark_plus_colors()`, inclusive `titleBar.activeBackground`; a cor do espaço precisa entrar dentro do escopo de cada tema (`[Dark+]`, `[Cursor Dark]`, `[Cursor Light]`) e `ensure_editor_dir` precisa preservá-la. A barra de estado ganha o nome do espaço à esquerda.

### D6a — `scripts/instalar` e `scripts/abrir-janela`

`scripts/abrir-janela` (hoje `scripts/abrir-janela:1-70`):

- Sem argumento: garante o guia e abre o Início. Não abre mais o editor direto.
- `--espaco <id>`: garante o guia e pede a ele para abrir aquele espaço (D6). Id que não existe abre o Início com o aviso «Esse espaço não existe mais. O atalho pode ser apagado.».
- Garantir o guia: se `guia.lock` está livre, sobe `python -m workspace_agent.guia` desligado do terminal e espera `guia.json` responder.
- Deixa de matar o `workspace_agent` que está na 8765 (`scripts/abrir-janela:34-51`). Mata só o runtime antigo, sem `--espaco` e sem `guia`, uma vez, para a passagem de versão.
- O log passa a ser por destino: `abrir-inicio.log` e `espacos/<id>/abrir-janela.log`, com a mesma redação de `crsr_`, `wsa_`, `Bearer`, URL do túnel e tokens, mais o prefixo da credencial interna. A notificação de falha diz o nome do espaço.

`scripts/instalar` (passo `atalho`, `scripts/instalar:342-350`, e `STEPS`, `installer.py:15-26`):

- O passo continua `atalho`, com o mesmo id em `STEPS` e em `--lista` (o teste `test_15_3_script_and_runtime_list_the_same_steps` exige as duas listas iguais). O rótulo passa a «Atalho do Início na área de trabalho e no menu de aplicações».
- `shortcut.py --verificar` confere o lançador geral (`Exec=scripts/abrir-janela`, `Comment` do Início) e os lançadores dos espaços que já existem em `espacos/`. `shortcut.py` sem argumento grava o geral e repara os dos espaços que apontam para outro caminho desta cópia. O instalador não cria lançador de espaço novo.
- A mensagem final passa a «Pronto. Abra o Início pelo atalho workspace-agent ou com scripts/abrir-janela.». `DONE` em `installer.py:30` muda junto.
- O modo `--app` continua o do botão Instalar, que passa a ficar no Início.

### D6 — Um processo por espaço, com lock (ponto I)

`espacos/<id>/espaco.lock` com `fcntl.flock` exclusivo, segurado pelo runtime enquanto vive. `runtime.json` (`0600`) grava pid, porta local e credencial do runtime, e é apagado ao sair.

Quem sobe quem:

```text
lançador do espaço X ──► abrir-janela --espaco X
        │ garante o guia (sobe se guia.lock livre)
        └► POST guia /controle/abrir {espaco: X}
                 │
                 ├─ X sem runtime ─────► guia sobe runtime X com janela
                 ├─ X sem janela ──────► guia pede a X: /controle/janela
                 └─ X com janela ──────► relança code-oss com o mesmo
                                         --user-data-dir: o Code-OSS
                                         entrega à janela aberta (sai 0)
```

O runtime é sempre quem lança a janela, e passa `WORKSPACE_AGENT_ESPACO`, `WORKSPACE_AGENT_LISTENER` e a credencial no ambiente do Electron. A extensão só sobe um runtime se a janela foi aberta sem ele (por exemplo, pela lista de recentes do sistema): lê o espaço do ambiente ou do caminho do `--user-data-dir` (`context.globalStorageUri` fica dentro dele) e roda `--espaco <id> --joined`. Se o lock está tomado, esse segundo runtime sai na hora e a extensão lê `runtime.json`. A corrida de hoje em `startRuntime` some porque quem decide é o lock, não a extensão.

Fechar a janela: `deactivate` posta `/aplicativo/fechar` na escuta do próprio espaço, com a credencial. O runtime grava as conversas e encerra; com run em curso, fica sem janela até ela terminar e então encerra. Nunca toca no guia nem noutro espaço. O relançar com o mesmo `--user-data-dir` sai em 2 s com código 0, então `editor_has_left` (`__main__.py:260-266`) não pode usar o processo do relançamento para concluir que a janela fechou; a janela de referência é a que o runtime lançou.

`scripts/abrir-janela` deixa de matar o processo da 8765. Para a passagem da versão antiga, mata só um `workspace_agent` sem `--espaco` e sem `guia` na porta (o runtime antigo), uma vez.

### D7 — Guia (pontos C e J)

`python -m workspace_agent.guia`. Lock em `guia.lock`. Descoberta em `guia.json` (pid, porta de controle em `127.0.0.1`, porta da casa) e credencial em `guia-credencial.json` (`0600`), gerada a cada subida. Quem sobe primeiro: qualquer lançador (`abrir-janela` com ou sem `--espaco`) e qualquer runtime de espaço que não ache o guia. Dois guias não sobem: o segundo encontra o lock e sai com código 0.

O guia continua depois que a última janela fecha, porque o celular precisa dele para os espaços fechados. O Início tem Encerrar o guia. Subir com a sessão (`~/.config/autostart/workspace-agent-guia.desktop`) é uma opção do Início, desligada no começo. Se a 8765 estiver ocupada por outro programa, o guia não fica em silêncio: o Início e o Logs dizem «A porta 8765 está ocupada por outro programa.», e o guia continua para o Início funcionar.

Encaminhamento:

| Rota do celular                                                    | No guia                                                                                                                                                                     |
| ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET /pastas`                                                      | Do disco: `espacos/*/espaco.json`, `{name, path: raiz principal}`, na ordem de criação                                                                                      |
| `GET /conversas`                                                   | Do disco e dos runtimes no ar: junta as conversas de todos os espaços (abas abertas e histórico), agrupadas por espaço na ordem de `GET /pastas`, `folder` = nome do espaço |
| `GET /comandos?pasta=`                                             | Ao runtime do espaço com esse nome                                                                                                                                          |
| `POST /runs`                                                       | Ao runtime do espaço com o nome de `folder`; o 201 atualiza o índice agente → espaço                                                                                        |
| `GET /runs/{a}/{r}`, `POST /runs/{a}`, `POST /runs/{a}/{r}/cancel` | Ao runtime dono do agente `a`, pelo índice                                                                                                                                  |
| `GET /modelos`, `POST /modelos`                                    | No próprio guia: lista unida dos espaços e escolha do celular (D11)                                                                                                         |

Nome que não é espaço → 404 «Essa pasta não está na lista.», como hoje. Agente desconhecido → 404 do mesmo jeito que o runtime responde hoje. Rota desconhecida com segredo certo → 204 vazio, como hoje (`http.py:313-315`).

Credencial interna (J): o guia confere o segredo do celular, tira o `Authorization` e manda o pedido para `http://127.0.0.1:<porta do espaço>/celular/<rota>` com `Authorization: Bearer <credencial do runtime>`. O runtime confere com `compare_digest`. O runtime fala com o guia pela credencial do guia. A extensão recebe a credencial do runtime no ambiente e manda em todo pedido. Toda rota da escuta local pede a credencial, salvo `/mcp/retorno`: o navegador desta máquina não manda cabeçalho, e o `state` do OAuth já amarra o retorno ao login pendente (`editor_settings.finish_login`). O endereço de retorno continua o da escuta do espaço (`http.py:432`), porque o login acontece no espaço. O guia nunca lê `accounts.json`. As credenciais não entram em log, tela, `conversations.json` nem no celular; `scripts/abrir-janela` já troca `wsa_…` e `Bearer …` por `***` e passa a cobrir o prefixo da credencial interna.

### D8 — Espaço fechado (ponto B)

O guia conhece todos os espaços pelo disco. `GET /pastas` e `GET /conversas` não sobem runtime. Qualquer outra rota de um espaço sem runtime sobe o runtime dele sem janela (`--espaco <id> --sem-janela`), espera `runtime.json` e a escuta responderem (até 10 s; o app espera 20 s) e encaminha. Subida falhou → 502 «A run não começou.» em `POST /runs` e `POST /runs/{a}`, que o app já trata, e 502 nas outras.

Desce: o runtime sem janela encerra depois de 10 minutos sem pedido do guia e sem run em curso. Run em curso nunca é cortada por ociosidade. A pessoa que abre a janela de um espaço que está no ar sem janela ganha a janela nesse runtime (`/controle/janela`), e a ociosidade deixa de contar.

O guia lê `conversations.json` de um espaço sem runtime. O arquivo é trocado de forma atômica (D9), então a leitura nunca pega metade.

### D9 — Gravação contínua (ponto H)

`Runs.changes.bump` (`runs.py:270-271`) já avisa cada mudança do fio. Um gravador no runtime junta os avisos e grava `conversations.json` no máximo uma vez por segundo, no fim de cada run e ao fechar. A gravação é `tmp` + `os.replace` (já é assim em `_write`, `copy_store.py:80-95`), com `fsync` antes da troca. O runtime é o único escritor do arquivo do seu espaço (lock do D6), então o ler-juntar-regravar de `_write_conversations` deixa de disputar com outro processo. A redação de segredos continua a mesma (`_redact`, `copy_store.py:335-339`).

### D10 — Contas e Detalhes (ponto E)

- **Detalhes** é a aba de conta da janela do espaço: inicial, nome, e-mail, plano, consumo do período, renovação, Abrir a conta no Cursor e Trocar. Não há lista de contas nem troca.
- **Trocar** renova a chave da mesma conta. Confere a nova em `GET /v1/me` antes de gravar (hoje `replaceKey` grava sem conferir, `editor_settings.py:1365-1383`) e recusa se o e-mail devolvido for outro: «Essa chave é de outra conta. Para usar outra conta, crie outro espaço.» Sem e-mail na resposta, compara o nome da chave e, se diferir, pede confirmação.
- **Contas no Início:** Adicionar (confere antes de gravar, também corrige o `_add` que hoje grava sem conferir, `editor_settings.py:569-584`), Sair e Apagar. Novo espaço tem «Adicionar conta» no próprio formulário.
- **Apagar conta** lista antes os espaços que a usam. Confirmado, remove a chave e `browser/<id>/`. Os espaços ficam no disco, marcados «sem conta»: o Início oferece «Escolher conta» para eles, a única troca de conta permitida, porque a anterior deixou de existir. Conversas, MCP e tokens desses espaços ficam até a pessoa apagar o espaço. Hoje Apagar remove conversas, MCP e tokens da conta (`copy_store.erase`, `copy_store.py:198-203`); passa a ser Apagar espaço que remove os dados de um espaço.
- **Sair** tira a chave da lista e deixa o resto, como hoje; o espaço fica «sem conta» até a mesma conta entrar de novo (mesmo id).

### D11 — Modelo do celular

Decidido com a pessoa em 2026-12-16. O app lista as conversas de todos os espaços, agrupadas por espaço, e conversa com elas; um chat novo aberto pelo app nasce no espaço escolhido e roda na máquina. O Android não muda, e ele carrega a lista de modelos uma vez, ao abrir a tela de pastas, por `GET /modelos` sem pasta; escolher um modelo já chama `POST /modelos`, antes de a pessoa escolher a pasta (`cloud-agent/.../application/OpenFolders.kt`). Por isso a lista não pode ser a do espaço escolhido. A regra vale para qualquer espaço, Cursor ou, depois de `claude-na-run`, Claude:

- **Lista.** Cada runtime guarda a lista que leu da conta em `espacos/<id>/modelos.json` (id, nome, pontos; sem chave). `GET /modelos` responde no guia com a união dessas listas, sem repetir id e sem subir runtime. Sem nenhuma lista guardada, o guia pede ao primeiro espaço com conta, sem janela. Sem nenhum espaço com chave, 409, como hoje.
- **Escolha do celular.** `POST /modelos` grava a escolha (id e pontos) em `guia.json`, conferida contra a lista unida. Não muda o `model.json` de nenhum espaço: o modelo do editor é do editor. `GET /modelos` devolve essa escolha; sem ela, Auto.
- **Chat novo** (`POST /runs`). O guia encaminha com a escolha do celular num campo interno. O runtime usa esse modelo se ele está na lista do espaço; senão, a escolha do espaço (`model.json`). A conversa grava o modelo com que nasceu.
- **Chat existente** (`POST /runs/{a}`). O runtime usa o modelo gravado na conversa, e não a escolha global, como faz hoje (`runs.py:420`, `_prepare_model`). Conversa sem modelo gravado usa a escolha do espaço.

Recusadas: o «espaço do celular» (último espaço que o celular nomeou), porque a lista podia ser de outro espaço que não o que a pessoa vai escolher; uma escolha que grava no `model.json` do espaço, porque o celular mudaria o modelo do editor; um espaço fixo escolhido no Início.

### D12 — Conexão do celular no Início (ponto D)

A seção Celular do Início junta o que hoje é a aba App: Cabo e Wi-Fi (endereço da casa, segredo, Copiar segredo, Gerar outro), Túnel (Ligar, Desligar, Verificar e Instalar o `cloudflared`), Subir com a sessão e Encerrar o guia. Instalar este computador (`scripts/instalar --app`), que também grava e confere o lançador geral, fica no Início. Na janela do espaço, Configurações perde App e Pastas; a aba Área de trabalho passa a «Recriar atalho deste espaço».

### D13 — Editor por espaço (ponto G)

- **`--user-data-dir`:** um por espaço, `espacos/<id>/editor`. Spike de 2026-12-16 com o binário `../code-oss/.build/electron/code-oss`, sem a extensão e com diretórios temporários: duas janelas com diretórios diferentes ficaram no ar juntas, cada uma com o seu socket `vscode-<hash>-1.15-main.sock` em `$XDG_RUNTIME_DIR` e o seu `code.lock`; relançar com o mesmo diretório saiu em 2 s com código 0, sem terceiro processo; a janela A gravou no seu `storage.json` o `.code-workspace` de duas raízes. O lock vem de `environmentMainService.ts:52` (`createStaticIPCHandle(userDataPath, …)`) e `ipc.net.ts:774-797`. A cor da barra não foi conferida a olho (não há ferramenta de captura nesta máquina); fica na verificação manual.
- **Extensões:** por espaço, em `espacos/<id>/editor/extensions` (o `--extensions-dir` já é passado, `window.py:89`). Compartilhar a pasta entre dois Electron ao mesmo tempo arrisca a disputa do `.obsolete` e da instalação. A migração copia as extensões de hoje para cada espaço. A galeria instala no espaço aberto.
- **Ainda compartilhado pelo Code-OSS:** `~/.vscode-oss-dev/argv.json` (sem flag para mudar) e `~/.vscode-oss-shared`. Nenhum guarda dado do produto; aceitável.
- **Tema e configurações:** por espaço, nascem do `settings.json` de hoje na migração e do padrão Dark+ num espaço novo.

### D14 — Migração (ponto F)

Decidido com a pessoa em 2026-12-16: nenhum espaço nasce sozinho. A pessoa cria cada espaço (conta e diretório), como faria do zero, e os dados antigos entram nele.

Na primeira subida do guia em que `espacos/` não existe e a raiz tem `folders.json` ou `accounts.json`, o guia move os arquivos antigos para `migracao-<data>/` (renomear, não apagar) e grava ali `indice.json`: os pares (conta, pasta) que têm conversas, com o número de conversas, e as contas com MCP, plugins e tokens. Antes, `adopted_key_path` (`copy_store.py:230-246`) continua adotando `platform-key.json`. `accounts.json`, `browser/`, `pessoal/` e `phone-secret.json` ficam onde estão.

O Início abre vazio e mostra «Dados da versão anterior», com cada par, o número de conversas e Criar espaço, que abre Novo espaço com a conta e o diretório já escolhidos. Ao gravar um espaço novo:

1. As conversas de cada par (conta do espaço, um dos diretórios do espaço) entram no espaço, com `folder` = nome do espaço e o nome antigo da pasta em `dir`. Cada conversa entra num espaço só: o par sai do índice.
2. Conversa sem conta entra no primeiro espaço criado com o diretório dela.
3. Servidores MCP, plugins (com `plugins/<nome>`) e tokens com a conta do espaço são copiados; os sem conta também. Novo espaço mostra «Trazer servidores, plugins e tokens antigos desta conta», ligado quando há o que trazer. É cópia: um segundo espaço da mesma conta pode trazer de novo.
4. O `editor/` antigo vai para o primeiro espaço criado depois da atualização; os seguintes recebem cópia de `editor/User/settings.json` e de `editor/extensions/`.
5. `model.json` e `skills.json` antigos são copiados para cada espaço novo. As worktrees de um diretório vão para o primeiro espaço com esse diretório.
6. Sem contas: o Início mostra só as pastas, e um espaço criado com uma delas recebe as conversas sem conta dela.

O que nenhum espaço adotou fica em `migracao-<data>/` até a pessoa escolher «Descartar dados antigos» no Início, que pede confirmação e lista o que sobrou. Com `espacos/` existente, a mudança dos arquivos não corre de novo; a adoção continua até o índice esvaziar ou ser descartado. Enquanto não há espaço, o celular vê a lista de pastas vazia, como hoje sem pastas.

Recusadas: um espaço por conta, automático (juntava diretórios que a pessoa quer separados); um espaço por par, automático (criava espaços e lançadores que a pessoa talvez não queira). Nos dois, a pessoa teria de desfazer.

### D15 — Recursos (ponto K)

Por espaço aberto: um Electron (centenas de MB) e um Python com a ponte do SDK por `(conta, cwd)`. Espaço sem janela: só Python e ponte, e desce ocioso. O guia é um Python pequeno e o `cloudflared` é um só. Não há limite de espaços abertos; a verificação manual mede dois espaços abertos e um sem janela.

### D16 — Uma change só, em quatro etapas

A change fica uma só, `espacos`, com uma issue. As tarefas seguem quatro etapas, cada uma deixando o produto de pé: 1) modelo de espaço, dados isolados e escopo constante, com um espaço só; 2) Início, lançadores e janela por espaço; 3) guia, porta 8765, túnel e encaminhamento; 4) adoção dos dados antigos. A etapa 4 é pré-requisito para a pessoa usar o código da etapa 1 com os dados reais; por isso a etapa 1 lê os dados antigos como «espaço implícito» até a 4 existir. Motivo de não fatiar: a convenção é uma change por vez, e as quatro mudam as mesmas specs e os mesmos arquivos (`__main__.py`, `runs.py`, `editor_settings.py`); quatro changes abertas sobre os mesmos arquivos geram anotação cruzada a cada passo. Se a pessoa preferir fatiar, `/opsx-update` separa antes do `/opsx-apply`.

## Risks / Trade-offs

- Dois runtimes com a mesma conta e o mesmo diretório abrem duas pontes do SDK com o mesmo `--workspace` e o mesmo armazém local → o armazém é escopado por caminho e já é usado por várias runs da mesma ponte; a verificação manual roda duas runs em dois espaços que dividem um diretório.
- O guia vira ponto único para o celular → ele é pequeno, não guarda chave e não depende das janelas; se cair, o próximo lançador o sobe de novo.
- O índice agente → espaço pode ficar velho se um espaço apagar uma conversa → o guia reconstrói o índice do disco quando um agente não é achado, antes de responder 404.
- O app trata só 201 em `POST /runs/{a}`; o steer em curso responde 200 e o app mostra erro (lacuna de hoje, `runs.py:659-697`) → fora desta change; o guia repassa o código do runtime sem mudar.
- Primeira ação num espaço fechado demora a subida → limite de 10 s, dentro dos 20 s do app.
- Cópia das extensões por espaço gasta disco → aceitável; o Início mostra o tamanho do espaço.
- Dados antigos que a pessoa esquece de adotar → o Início mostra «Dados da versão anterior» até o índice esvaziar ou a pessoa descartar; nada é apagado sem confirmação.
- O celular escolhe um modelo que o espaço não tem → a run usa a escolha do espaço e responde 201 como sempre; o app não mostra aviso, porque não muda.
- `docs/design/editor.html` é o contrato visual e ainda mostra Pastas, App e a troca de conta → a tarefa 2.1 atualiza o desenho e cria a maquete do Início antes de qualquer código de tela.

## Open Questions

Resolvidas com a pessoa em 2026-12-16 (task 0.5):

- O guia continua no ar depois que a última janela fecha (D7), com Encerrar o guia e Subir com a sessão desligado no começo.
- Migração: nenhum espaço automático; a pessoa cria os espaços e os dados antigos entram neles (D14).
- Celular: lista de conversas de todos os espaços, agrupadas por espaço; lista de modelos unida; a escolha do celular vale para chat novo, e o chat existente mantém o seu modelo (D11). O «espaço do celular» saiu.
