## Context

Depois da `claude-na-run`, cada conta de `accounts.json` tem `provider` (`cursor` ou `claude`), `espaco.json` grava o provedor da conta ao nascer, e o runtime do espaço monta uma porta só (`SdkPort` ou `ClaudePort`) pelo provedor (D1, D3 e D4 da `claude-na-run`). `domain.py` tem `PROVIDERS = ("cursor", "claude")` e `provider_from` lê valor desconhecido como `cursor`. O Início (`lobby.py`) trata espaço cuja conta não tem chave como «sem conta» (`_has_key`). Detalhes vem de `editor_settings.py`.

A janela é o Code-OSS do clone `../code-oss` (versão 1.151.0), lançado por `window.py` com `--user-data-dir=espacos/<id>/editor`, `--extensions-dir=<user-data-dir>/extensions` e a extensão própria por `--extensionDevelopmentPath`. O chat do workspace é a vista `workspaceAgent.chat`, no contêiner `wa-chat` de `secondarySidebar` (`editor-extension/package.json`). Os atalhos da faixa chamam `show(...)`, que devolve o foco com `keepChat()` (`workspaceAgent.chat.focus`). A galeria (`gallery.py`) baixa do Open VSX por `GET /api/<ns>/<nome>` e extrai o `.vsix` em `editor/extensions`.

Conferido em 2026-12-19 no Open VSX: `Anthropic/claude-code` 2.1.353, `verified: true`, `engines.vscode ^1.94.0`, sem `enabledApiProposals`, com pacote por plataforma (`linux-x64`, `linux-arm64`, `alpine-*`, `darwin-*`, `win32-*`). `GET /api/Anthropic/claude-code` sem plataforma devolveu o pacote `alpine-arm64`; a galeria de hoje instalaria o binário errado. O `package.json` da extensão contribui o contêiner `claude-sidebar-secondary` em `secondarySidebar` (vista `claudeVSCodeSidebarSecondary`, `when: !claude-code:doesNotSupportSecondarySidebar`), o contêiner `claude-sessions-sidebar` na faixa (vista `claudeVSCodeSessionsList`), os comandos `claude-vscode.sidebar.open`, `claude-vscode.editor.open` («Open in New Tab»), `claude-vscode.editor.openLast` («Open»), `claude-vscode.primaryEditor.open` e `claude-vscode.newConversation`, o painel de editor `claudeVSCodePanel` (`activationEvents: onWebviewPanel:claudeVSCodePanel`), a configuração `claudeCode.preferredLocation` (`sidebar` | `panel`, padrão `panel`, em que `panel` é a aba do editor), `claudeCode.lockEditorGroups` (padrão `true`: trava os grupos que a extensão abre para as abas dela, e arquivos vão para outro grupo), `claudeCode.openSessionsInActiveGroup` (padrão `false`) e `capabilities.untrustedWorkspaces.supported: false`.

O layout das duas metades não está na extensão do workspace: está no fork, em `../code-oss/src/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.ts` (lido, não editado). Ali, a barra auxiliar (o chat) é forçada visível e fica com metade da largura (`balance`); a parte do editor é o Visualizador e fica na metade esquerda, escondida quando outro painel da faixa está aberto (`showPane`); e todo editor que abre (`onWillOpenEditor`) leva ao Visualizador (`showViewer`).

O celular fala com o guia, que encaminha ao runtime do espaço: `GET /conversas` (`agentId`, `runId`, `folder`, `status`), `GET /runs/<agente>/<run>` (linhas JSON de `render_line`), `POST /runs`, `POST /runs/<agente>` e `POST /runs/<agente>/<run>/cancel`, `GET /comandos` e `GET /modelos`.

## Goals / Non-Goals

**Goals:**

- Usar o plano Claude da pessoa dentro da janela do espaço, pela extensão oficial, sem o app tocar em credencial.
- O painel da extensão no lugar exato do chat, sem a pessoa arrumar a janela.
- Várias contas do Claude na máquina, cada uma na sua pasta de configuração.
- Listar e ler no celular as conversas da extensão, sem escrever nas pastas das contas e sem vazar segredo.
- Nenhuma mudança para os espaços Cursor e Claude com chave.

**Non-Goals:**

- Os Non-goals da `proposal.md`.
- Implementar nesta passagem.

## Decisions

### D1. Provedor `claude-extension`

`PROVIDERS` ganha `claude-extension`. A conta de extensão em `accounts.json` é `{"id", "name", "provider": "claude-extension", "configDir"}`, sem `key`, `email`, `adminKey` nem `label`; `configDir` é `default` (a conta padrão da máquina) ou `contas-claude/<id>` (D2). `espaco.json` grava o mesmo provedor e ele não muda. «Conta pronta» deixa de ser «tem chave»: `account_ready(record)` é verdadeiro para conta `claude-extension` sem chave e, nas outras, quando há chave. O Início, Escolher conta e o runtime usam essa função no lugar de `_has_key`.

Alternativas recusadas:

- `provider: "claude"` com `auth: "extension"`. Todo leitor de `provider == "claude"` da `claude-na-run` (porta, modelos, gasto, chave Admin, skills) teria de olhar um segundo campo; esquecer um ponto abriria a `ClaudePort` sem chave.
- Espaço sem conta nenhuma. A pessoa pediu a escolha do método na criação da conta, e o espaço sem conta já significa «conta apagada» no Início.

### D2. Conta de extensão = uma pasta de configuração

Decisão da pessoa: pode haver **várias contas do Claude** na máquina. Cada conta de extensão é uma pasta de configuração do Claude Code (`CLAUDE_CONFIG_DIR`), onde a extensão guarda o login e as sessões:

- **Conta padrão da máquina** (`configDir: "default"`): aponta para o `~/.claude` que já existe. No máximo uma conta padrão.
- **Outras contas** (`configDir: "contas-claude/<id>"`): pasta isolada que o app cria vazia, com modo `0700`, em `contas-claude/<id>/` na raiz de dados compartilhada (ao lado de `accounts.json`, fora de `espacos/<id>/`). O app só cria a pasta; o que entra nela é a extensão quem grava.

O login continua no painel da extensão: o app nunca lê, copia nem grava credencial, em nenhuma das pastas. O espaço escolhe a conta e ela fica fixa nele (ADR-006). Várias contas e vários espaços coexistem, e dois espaços podem usar a mesma conta (mesma pasta, mesmo login). Apagar a conta tira só o registro em `accounts.json`; **nunca** apaga a pasta da conta nem o `~/.claude`, e o texto de Apagar diz onde a pasta ficou. Os espaços dela ficam sem conta, como hoje.

O caminho da pasta é resolvido pelo runtime: `default` → `~/.claude`; `contas-claude/<id>` → sob a raiz de dados, recusado se sair dela (`..`, link simbólico). O id vem do app, não do que a pessoa escreve.

Alternativas recusadas:

- **Uma conta de extensão por máquina** (o desenho anterior): não atende quem tem mais de uma conta Claude. Fica como **recuo** se o spike 1.2 mostrar que a extensão no Code-OSS não respeita `CLAUDE_CONFIG_DIR` (nem pelo ambiente nem por `claudeCode.environmentVariables`; D5).
- Pasta da conta dentro de `espacos/<id>/`: a conta deixaria de ser da máquina e não seria compartilhada entre espaços.
- O app pedir login ou copiar credenciais entre pastas: contra a decisão 4 da pessoa.

### D3. Instalação automática, sempre a última estável, no pacote da plataforma

Decisão da pessoa: a extensão segue **sempre a última versão estável** do Open VSX, e as atualizações entram normalmente. Não há constante de versão no código.

- **Pedido.** A galeria ganha `install_open_vsx(..., platform=)` para esta extensão, que pede `GET /api/Anthropic/claude-code/<plataforma>/latest` (conferido em 2026-12-19: devolveu 2.1.353, `targetPlatform: linux-x64`, `preRelease: false`, `verified: true`), confere `verified`, `namespace`, `name`, `targetPlatform` e `preRelease: false`, e baixa só por `files.download` do Open VSX. Se `latest` vier como pré-lançamento, a galeria procura em `allVersions` a mais nova com `preRelease: false` (a confirmar na implementação). A plataforma vem de `platform.machine()`: `x86_64` → `linux-x64`, `aarch64` → `linux-arm64`; outra recusa com frase clara. A busca sem plataforma continua para as outras extensões.
- **Quando.** Ao criar o espaço com conta de extensão (no Início, depois de gravar o espaço), ao subir o runtime do espaço e uma vez a cada 24 h com o runtime no ar: o runtime compara a versão instalada com a `latest` e, se houver uma mais nova, baixa e extrai ao lado; a anterior só sai depois de a nova estar extraída por inteiro.
- **Atualização automática.** O Code-OSS do clone não tem `extensionsGallery` no `product.json`, então o atualizador nativo (`extensions.autoUpdate`) não alcança o Open VSX; quem atualiza é o runtime, como acima. O `settings.json` do espaço **não** desliga `extensions.autoUpdate` (antes o design desligava). Uma versão nova instalada com a janela aberta só vale quando o host de extensões reinicia (reabrir ou recarregar a janela); até lá o painel segue na versão carregada. Medido no spike 1.2 (`alteracoes.md`): o Code-OSS pega a pasta nova sozinho e reescreve o `extensions.json` (o runtime não precisa), a janela só troca ao recarregar, e **apagar a pasta antiga com a janela aberta quebra o próximo painel** («webview/index.js could not be fetched»; `remove_older` só pode rodar sem janela usando a versão antiga).
- **Falhas.** Sem rede ao criar, o espaço nasce e a janela abre: o grupo da metade direita mostra uma aba do workspace com «A extensão do Claude não foi instalada.» e Tentar de novo. Sem rede ao atualizar, a versão instalada continua e a conferência volta no próximo ciclo. Logs registra a falha sem URL de download.
- **Versão em Logs.** Ao subir e ao atualizar, Logs registra a frase fixa «Extensão do Claude na versão <x.y.z>.», sem caminho nem conteúdo, para ligar um defeito do leitor (D7) a uma versão.

Alternativa recusada: **versão fixada** numa constante, subida por change deliberada. Seguraria o formato das sessões, mas atrasaria correções e recursos da Anthropic, e a pessoa prefere a extensão em dia. O risco de uma atualização mudar o formato dos `.jsonl` fica com o leitor tolerante (D7) e a versão em Logs.

### D4. A extensão é o chat: aba do editor num grupo travado na metade direita

Decisão da pessoa: a extensão abre como **aba do editor** (a tela dela com a faixa de abas, várias conversas lado a lado e o botão de nova conversa), num grupo de editor **travado** na metade direita, onde hoje fica o chat. A pessoa não fecha essa área nem arrasta as abas para fora dela.

Como fica a janela no espaço com extensão:

- **Modo da janela.** O runtime expõe o provedor em `GET /espaco`. `ensure_editor_dir` grava no `settings.json` do espaço `workspaceAgent.rightHalf: "claudeEditor"` (lido pelo fork), `claudeCode.preferredLocation: "panel"` (aba do editor; é o padrão, gravado para não depender dele), `claudeCode.lockEditorGroups: true`, `claudeCode.openSessionsInActiveGroup: false` e `workbench.editor.dragToOpenWindow: false`. `extension.js` chama `setContext("workspaceAgent.extensionSpace", true)`.
- **Chat do workspace fora.** A vista `workspaceAgent.chat` ganha `when: "!workspaceAgent.extensionSpace"`; o provedor do chat não é registrado; a barra auxiliar fica escondida e deixa de ser forçada visível.
- **Dois grupos de editor, 50/50.** A parte do editor ocupa a largura inteira com dois grupos: o da esquerda é o Visualizador (arquivos, como hoje) e o da direita é o **grupo Claude**, travado (`workbench.action.lockEditorGroup`), só com abas `claudeVSCodePanel`. Quando um painel da faixa (Arquivos, Source Control, Logs, …) abre, a barra lateral ocupa a metade esquerda e o grupo do Visualizador encolhe a zero; o grupo Claude continua com a metade direita. Assim a regra «a esquerda troca o painel e o chat fica» continua valendo, com o grupo Claude no papel do chat.
- **Abrir arquivo leva ao Visualizador.** `onWillOpenEditor` continua levando ao Visualizador, mas só para editor que não é aba do Claude; o arquivo abre no grupo da esquerda. Uma aba do Claude abre sempre no grupo Claude, sem trocar o painel da esquerda.
- **Guardião das abas**, em `extension.js`, pela API pública `vscode.window.tabGroups` (`onDidChangeTabs`, `onDidChangeTabGroups`) e comandos do workbench: (a) aba `claudeVSCodePanel` fora do grupo Claude volta para ele (`workbench.action.moveEditorToRightGroup` ou equivalente); (b) aba que não é do Claude dentro do grupo Claude vai para o grupo da esquerda; (c) fechar a última aba do Claude reabre uma com `claude-vscode.editor.openLast` no grupo Claude; (d) grupo Claude fechado ou fundido é recriado: o guardião **não cria nem trava grupo próprio** (medido no 1.2: a extensão cria e trava o dela, e um grupo extra do guardião vira o 3º grupo); ele chama `openLast` com o layout intocado e, com o grupo Claude sozinho, `workbench.action.newGroupLeft` para o Visualizador. Nova conversa (`claude-vscode.newConversation`, botão da extensão) abre nova aba no mesmo grupo: a extensão procura o grupo que já tem aba dela, mesmo com o foco em outro.
- **Faixa de ícones.** `keepChat()` passa a focar o grupo Claude (`workbench.action.focusSecondEditorGroup`, ou a última aba do Claude); os atalhos da faixa trocam só a metade esquerda. O ícone de Sessions da extensão (`claude-sessions-sidebar`) fica na faixa e abre na metade esquerda; escolher uma sessão abre a aba no grupo Claude.
- **Abas visíveis.** A faixa de abas do editor fica ligada no espaço com extensão (o `showTabs: none` vale só para o Início).

**Custo de travar.** O layout das duas metades está no fork (`shell.contribution.ts`): ele força a barra auxiliar visível, dá à parte do editor só a metade esquerda e esconde o editor quando outro painel abre. Nada disso se resolve só com a extensão do workspace: esta change **exige mudança no clone `../code-oss`** (git próprio), no modo `claudeEditor` dessa contribuição — sem barra auxiliar, editor na largura toda com dois grupos, encolher o grupo da esquerda quando um painel abre, e a exceção do Claude em `onWillOpenEditor`. O guardião das abas fica na extensão do workspace, pela API pública, para mexer o mínimo no fork. O fechamento e o arrasto não são impedidos na hora: são **desfeitos** logo depois (a aba volta, a conversa reabre). Impedir de verdade (esconder o X das abas só nesse grupo, recusar o soltar) pediria mexer no núcleo de abas do workbench, recusado por ser invasivo. Esse trabalho é bem maior que o da barra lateral.

Alternativas recusadas:

- **Barra lateral secundária** (`claudeCode.preferredLocation: "sidebar"`, vista `claudeVSCodeSidebarSecondary` no lugar de `wa-chat`). Quase sem fork e já travada pelo layout de hoje, mas mostra uma conversa por vez, sem a faixa de abas e as conversas lado a lado que a pessoa quer.
- Mover a vista da extensão por `moveView`: depende do estado gravado do Code-OSS e é frágil.
- Deixar o chat e a extensão lado a lado: quebra «as duas metades».
- Grupo Claude numa janela auxiliar do editor: deixa de ser a mesma janela.

### D5. Ambiente da janela: a pasta da conta, sem credencial da Anthropic

`window_environment`, no espaço com extensão:

- tira do ambiente do Electron `ANTHROPIC_API_KEY` e `ANTHROPIC_AUTH_TOKEN`, para a extensão usar o login do plano e uma chave da sessão gráfica não ser cobrada por engano;
- conta padrão: tira `CLAUDE_CONFIG_DIR`, e a extensão usa o `~/.claude`;
- outra conta: põe `CLAUDE_CONFIG_DIR` com o caminho absoluto da pasta da conta (D2). O terminal integrado herda a mesma pasta, e o `claude` dele usa a mesma conta.

**Ponto frágil.** O `package.json` da extensão (2.1.353, lido em 2026-12-19) não cita `CLAUDE_CONFIG_DIR`; ela tem `claudeCode.environmentVariables` (lista de `{name, value}`, `scope: machine`, «variáveis para as sessões na barra lateral e nas abas do editor»). Não se sabe se o processo que ela abre herda o ambiente da janela. O spike 1.2 confere, nesta ordem: (1) só o ambiente da janela; (2) **alternativa**: gravar `claudeCode.environmentVariables: [{"name": "CLAUDE_CONFIG_DIR", "value": "<pasta>"}]` no `settings.json` de usuário do espaço (o `--user-data-dir` é por espaço, e `scope: machine` vale nas configurações de usuário); (3) **recuo**: se nenhuma funcionar, volta a uma conta de extensão por máquina, no `~/.claude` (D2). **Medido no spike 1.2:** (1) funciona (processos nativos e terminal recebem a variável, e a extensão grava tudo na pasta da conta); (2) sozinha **não basta** (os processos nativos recebem, mas o host da extensão grava lock do IDE, `backups/` e `sessions/` no `~/.claude`, e o terminal não recebe); o recuo (3) não é necessário. Usar só (1). Ficam as duas, se o spike mostrar que só as duas juntas cobrem a aba e o login. Fora isso, o app não escreve outra variável.

**Vazamento entre contas.** Se a variável não pegar, a extensão de uma conta não padrão cai no `~/.claude` e usa o login de outra conta. Mitigação: além do spike, o runtime de um espaço de conta não padrão confere, só pela data de modificação e sem abrir arquivo, se aparecem sessões dos diretórios do espaço em `~/.claude/projects/` depois da subida da janela; se aparecem, Detalhes e Logs avisam «A extensão pode estar usando a pasta padrão do Claude, e não a desta conta.».

Alternativa recusada: deixar o ambiente como está. A própria Anthropic avisa que `ANTHROPIC_API_KEY` presente substitui o login, e um `CLAUDE_CONFIG_DIR` herdado da sessão misturaria contas.

### D6. Runtime do espaço sem porta de run

O runtime do espaço com extensão sobe como os outros (lock, credencial interna, escuta em `127.0.0.1`, Logs, Arquivos, Extensões, Configurações), mas não monta `SdkPort`, `ClaudePort` nem `Runs`, não importa SDK, não lê nem grava `conversations.json` e não grava `modelos.json` com modelo (a lista unida do celular não ganha nada). No lugar de `Runs`, as rotas do celular recebem `ExtensionReadOnly`, com a mesma interface de leitura (`list_conversations`, `follow`, `list_commands`) e com `create`, `send` e `cancel` que respondem `409` em texto: «Este espaço é somente leitura no celular. Continue a conversa na extensão do Claude, no computador.».

**Aviso (task 1.3):** o app do celular (`../cloud-agent`) não lê o corpo do `409`: mostra um texto próprio por rota (criar: «Sem chave gravada, uma run local não começa.»; mandar: «Já existe uma run.»; cancelar: «Essa run já não pode ser cancelada.»). A pessoa decidiu (2026-12-19) abrir uma exceção ao ADR-006 (item 8), emendada no ADR-007 (item 6): o app muda numa change própria, depois desta, para mostrar o corpo do `409` e desabilitar o envio na conversa de espaço com extensão. Esta change entrega só o lado do runtime: a frase «somente leitura» fica no corpo da resposta, no Logs e no detalhe da conta, e aparece no chat do celular quando a change do app sair.

Alternativa recusada: o guia ler as sessões direto, sem subir o runtime. Quebraria o encaminhamento por espaço do ADR-006 e o escopo constante.

### D7. Sessões da extensão, só leitura

Mapeamento diretório → pasta de sessões: para cada diretório do espaço, `<pasta da conta>/projects/<encode(caminho)>/`, em que a pasta da conta é a do espaço (D2: `~/.claude` na conta padrão, `contas-claude/<id>/` nas outras), com `encode` trocando cada caractere fora de `[A-Za-z0-9]` por `-` (regra confirmada no spike 1.1 para `/` e `-`; `.` e `_` não apareceram nos caminhos lidos, e a regra vale também para eles pelo padrão). O leitor nunca lê a pasta de outra conta. A lista junta as pastas de todos os diretórios do espaço, porque não se sabe ainda qual raiz a extensão usa como `cwd` num workspace de várias raízes.

Leitura (`extension_sessions.py`):

- `encode_project_dir(path) -> str` e `session_lines(records) -> list[RunLine]` são funções puras, sem disco, sem rede e sem segredo.
- O leitor abre cada `*.jsonl` só para leitura, recusa link simbólico, confere que o caminho resolvido fica dentro de `<pasta da conta>/projects/<encode(diretório do espaço)>/`, lê no máximo 20 MiB por arquivo (os últimos 20 MiB, a partir de uma quebra de linha) e lista no máximo as 200 sessões mais recentes por data de modificação. Não toma lock e não escreve nada.
- **Leitor tolerante**, porque a extensão atualiza sozinha (D3): campo desconhecido é ignorado; linha que não é JSON, registro de tipo desconhecido, registro de subagente (`isSidechain`) e metadado são pulados sem derrubar a conversa. Sessão da qual nada se reconhece (formato mudou) continua na lista, e o fio dela é uma linha `assistant` com a frase fixa «Formato de sessão não reconhecido. Abra a conversa na extensão do Claude, no computador.». Arquivo que não abre some da lista e vai para Logs sem caminho completo. Nenhum desses casos derruba a lista nem o runtime.
- Os testes usam amostras sintéticas do formato visto no spike, sem conversa real, e uma amostra de formato «futuro» (tipos e campos inventados).
- `agentId` é `ext-<id da sessão>` (não `claude-…`, que é o prefixo da `ClaudePort`), `runId` é o id da sessão, `folder` é o nome do espaço (no guia) e `status` é `finished`. O app não sabe se a extensão ainda responde; a leitura é um retrato do disco a cada pedido.

Mapeamento para o fio (campos confirmados no spike 1.1, ver `alteracoes.md`): registro `type: user` com `message.content` texto (string ou bloco `text`), sem `isMeta`, `isCompactSummary` nem `isVisibleInTranscriptOnly` → `user`; registro `type: assistant`, bloco `text` → `assistant`; bloco `thinking` (campo `thinking`) → `thinking`; bloco `tool_use` (campo `name`, `id`) → `tool` só com o nome e o estado (`completed` ou `error`, pelo `tool_result` de mesmo `tool_use_id` num registro `user` posterior: `is_error` verdadeiro → `error`, falso ou ausente → `completed`; sem resultado → `running`). Cada registro `assistant` traz um bloco só. Os demais tipos de registro (`attachment`, `queue-operation`, `last-prompt`, `api-request*`, `file-history-*`, etc.) são pulados. Entrada e saída de ferramenta, anexos e imagens não entram no fio.

Alternativa recusada: mostrar a entrada e a saída das ferramentas. É onde aparecem conteúdo de arquivo, comandos e tokens.

### D8. Segredo fora do fio

Além de não mostrar entrada nem saída de ferramenta, todo texto que vai ao fio passa por uma limpeza pura (`scrub`) que troca por `[oculto]` os segredos conhecidos do processo (os de `secrets_in` das contas, o segredo do celular e a credencial interna) e padrões de credencial (`sk-ant-…`, `Bearer …`, `ghp_…`, `github_pat_…`, `xox…-`, chaves PEM). Os testes usam valores falsos. O spike não copia trecho de conversa para o repositório.

### D9. Detalhes e Contas

Detalhes, no espaço com extensão, mostra o nome da conta, o rótulo «Extensão do Claude» e a explicação: «Gasto, plano, uso da sessão (5 h) e semanal (7 dias) e o e-mail da conta ficam no painel da extensão, em Account & Usage → View details. O workspace não guarda chave nem credencial desta conta.» e o botão «Abrir o painel do Claude», que foca o grupo Claude da metade direita e abre a última conversa (`claude-vscode.editor.openLast`) se ele estiver vazio; lá a pessoa chega a «Account & Usage». Sem chave, Trocar, chave Admin, gasto estimado nem consumo do período. Em Contas, no Início, a linha da conta mostra o rótulo e a mesma explicação em uma frase, com Apagar (D2), e mostra se a conta é a padrão da máquina (`~/.claude`) ou uma pasta própria. Adicionar conta de extensão pede o nome e, se ainda não houver conta padrão, a escolha «Conta padrão da máquina (`~/.claude`)» ou «Nova conta (pasta própria)». O Início é outra janela e não tem o botão.

### D10. MCP, plugins, Skills e menu `/`

As abas MCP e plugins e Skills mostram só o aviso: «Neste espaço, a extensão do Claude usa a configuração da pasta da conta (`~/.claude` ou a pasta própria). MCP, plugins e skills do workspace não se aplicam.» Os arquivos do espaço (`mcp.json`, `plugins/`, `skills.json`) não são criados. `GET /comandos` responde a lista vazia, na forma de hoje. A Worktree do chat não existe nesse espaço; a Source Control nativa continua.

### D11. Relação com a `claude-na-run`

Esta change se implementa depois que a `claude-na-run` estiver mesclada. Não muda nada do espaço Claude com chave: `ClaudePort`, `claude-spend.json`, chave Admin, modelos e skills por provedor continuam só para `claude`. Toda decisão por provedor feita na `claude-na-run` com `provider == "claude"` é revista para não cair no ramo Cursor com `claude-extension` (por exemplo, `write_accounts` não copia chave ao topo; `models.py` e `usage.py` não chamam `api.cursor.com`).

### D12. ADR-007

O ADR-007 registra: a extensão `Anthropic.claude-code` entra num tipo de espaço próprio, como o chat dele, numa aba do editor travada na metade direita; o app a instala e a mantém na última versão estável do Open VSX, no pacote da plataforma; cada conta de extensão é uma pasta de configuração (`~/.claude` ou `contas-claude/<id>/`) passada por `CLAUDE_CONFIG_DIR`; o app não faz login nem guarda credencial da Anthropic; o runtime lê, sem escrever, as sessões da extensão desse espaço para o celular. Ele emenda o ADR-005 (item 1, «nunca pela extensão») e a RNF-003 (o processo não lê conversa do editor), só para o espaço com extensão.

## Risks / Trade-offs

- [Formato de sessão não documentado e que muda a cada atualização] → spike antes do código, leitor tolerante com «formato não reconhecido», amostras sintéticas nos testes, versão instalada em Logs. Uma atualização pode deixar o celular sem conseguir ler até o leitor ser ajustado; a conversa continua inteira na extensão.
- [Atualização com a janela aberta] → a nova versão só vale ao reabrir a janela; o spike 1.2 confere se o Code-OSS troca o painel antes disso.
- [Atualização que quebra a extensão no Code-OSS] → sem volta automática; a pessoa pode apagar a pasta da versão nova e o runtime baixa a última de novo. Registrar a versão em Logs ajuda a ver quando começou.
- [A extensão grava o `cwd` de outra raiz] → a lista junta todas as raízes do espaço (D7).
- [Webview da extensão no Code-OSS] → spike abre a extensão no Code-OSS 1.151 num espaço de teste antes de mexer na janela.
- [Travar o grupo exige o fork] → mudança no clone `../code-oss` (modo `claudeEditor` em `shell.contribution.ts`), com git e build próprios; o spike 1.2 diz o mínimo necessário antes do código.
- [Fechar e arrastar são desfeitos, não impedidos] → o X das abas e o arrasto continuam na tela; a aba volta e a última conversa reabre logo depois. Pode piscar. Impedir de verdade pediria mexer no núcleo de abas, recusado.
- [A extensão abre aba num grupo novo ou no grupo ativo] → `lockEditorGroups` e `openSessionsInActiveGroup: false` e o guardião devolvem a aba ao grupo Claude; o spike confere a ordem dos eventos.
- [Arquivo aberto pela extensão (diff, «abrir arquivo») cai no grupo Claude] → o grupo travado manda para outro grupo, e o guardião move para o Visualizador.
- [Guardião em laço com a extensão] → ele só move quando o estado está errado e ignora o próprio movimento.
- [Workspace não confiável] → a extensão fica desligada até a pessoa confiar na pasta; o app não desliga a confiança do Code-OSS.
- [Sessão grande ou muitas sessões] → limites de 20 MiB e 200 sessões.
- [Segredo em texto de mensagem] → `scrub` dos segredos conhecidos e padrões; entrada e saída de ferramenta nunca entram.
- [`CLAUDE_CONFIG_DIR` ignorado: a janela cai no `~/.claude` e usa o login de outra conta] → spike 1.2 antes do código, alternativa por `claudeCode.environmentVariables`, aviso no runtime (D5) e recuo para uma conta por máquina.
- [Pasta da conta apagada à mão] → a extensão pede login de novo; o app recria a pasta vazia ao abrir o espaço e nunca apaga uma.
- [Política da Anthropic] → uso pessoal; o app não oferece login, não lê `.credentials.json` nem repassa credencial.

## Migration Plan

Nada a migrar: os espaços e contas de hoje continuam. Reverter é apagar os espaços e a conta de extensão; uma versão anterior do app leria `claude-extension` como `cursor` (`provider_from`), por isso a reversão pede apagar esses espaços antes.

## Open Questions

Respondidas pela pessoa em 2026-12-19: várias contas de extensão, cada uma numa pasta de configuração (D2, que substituiu «uma conta por máquina»); `409` com texto «somente leitura» no celular (D6); seguir sempre a última versão estável, com atualização normal (D3); a conta padrão (`~/.claude`) é **sempre oferecida** em Adicionar conta, enquanto não houver conta padrão, sem o app abrir arquivo de credencial para saber se há login (o painel da extensão pede o login ao abrir, se faltar). Em 2026-12-19 a pessoa também definiu que o método **extensão é o padrão** na criação de conta e de espaço, e o espaço por chave de API é a exceção (quase não será usado); a opção «Confio nesta pasta» para carregar hooks e `.claude/agents` no espaço por chave fica fora desta change.

- Dá para obter o layout de dois grupos 50/50 com o Visualizador encolhendo a zero só com `vscode.setEditorLayout` e comandos públicos, ou o fork precisa de API própria? (spike 1.2)
- `claude-vscode.newConversation` e a lista de Sessions abrem a aba no grupo Claude travado ou criam um grupo novo? (spike 1.2)
- O Code-OSS carrega uma versão nova da extensão extraída com a janela aberta, ou só ao reabrir? (spike 1.2)
- `latest` do Open VSX pode apontar para pré-lançamento? (implementação, pela ficha)
- A extensão em workspace de várias raízes usa a primeira raiz como `cwd`? (spike 1.2)
- A extensão no Code-OSS respeita `CLAUDE_CONFIG_DIR` do ambiente da janela, só `claudeCode.environmentVariables`, ou nenhum? (spike 1.2; recuo em D2)
- O login de uma conta vale para dois espaços com a mesma conta (mesma pasta, `--user-data-dir` diferentes) sem pedir de novo? (spike 1.2)
- ~~Como o app em `../cloud-agent` mostra o texto do `409`~~ Respondida na task 1.3: não mostra o corpo; ver D6 e `alteracoes.md`.
