# Alterações e resultados — claude-extensao

Registro dos spikes. Sem trecho de conversa, prompt, caminho da pessoa nem token. Caminhos abaixo são placeholders.

## 1.1 Spike das sessões (2026-12-19, só leitura, `~/.claude/projects/`, conta padrão)

Amostra: 2 pastas de projeto, 50 arquivos `*.jsonl`, 0 linhas que não são JSON. Tamanho por arquivo: mediana ~2,2 MB, p90 ~6,6 MB, máximo ~20,2 MB; o máximo, 20,16 MB, está perto do limite de 20 MiB (20,97 MB) de D7, então o corte dos últimos 20 MiB vale.

- **Pasta da sessão:** `~/.claude/projects/<encode(cwd)>/<sessionId>.jsonl`. Em 50 de 50 arquivos o primeiro `cwd` codificado com «todo caractere fora de `[A-Za-z0-9]` vira `-`» é igual ao nome da pasta. Os únicos não alfanuméricos vistos nos caminhos foram `/` e `-` (`.` e `_` não apareceram). Nomes de pasta com ~50 caracteres; caminho longo (hash) não visto. O `cwd` muda dentro da sessão (subpastas após `cd`): o primeiro `cwd` do arquivo é o que bate com a pasta.
- **Id da sessão:** `sessionId` em cada registro, igual ao nome do arquivo sem `.jsonl` (100% dos registros).
- **Subagentes:** cada sessão pode ter uma pasta `<sessionId>/` com `subagents/` e `tool-results/`. Nos `*.jsonl` do nível superior `isSidechain` é `false` ou ausente (nenhum `true`); basta ler só `*.jsonl` do nível da pasta do projeto e continuar pulando `isSidechain: true`.
- **Tipos de registro (`type`):** `user`, `assistant`, `system`, `attachment`, `queue-operation`, `last-prompt`, `ai-title`, `mode`, `cost-state`, `tools-used`, `call-started`, `session-owner`, `api-request`, `api-request-blob`, `api-request-shape`, `api-request-route`, `file-history-snapshot`, `file-history-delta`, `pr-link`, `atis-latch`, `isolation-latch`. Só `user` e `assistant` carregam conversa. `ai-title` tem `aiTitle` (título possível).
- **Campos:** `user` e `assistant` têm `message{role,content}`, `uuid`, `parentUuid`, `timestamp`, `cwd`, `sessionId`, `isSidechain`, `version`. `message.content` do `user` é string (121) ou lista de blocos `text` (610), `tool_result` (6027) e `image` (4). No `assistant` é sempre lista, **um bloco por registro**: `text` (campo `text`), `thinking` (campo `thinking`, mais `signature`) e `tool_use` (`id`, `name`, `input`, `caller`). `tool_result`: `tool_use_id`, `content` (string ou lista), `is_error` (`false` 4605, ausente 1737, `true` 149). Dos 6030 `tool_use`, 6027 tinham `tool_result`.
- **Estado da linha `tool` (fecha o TBD do code-spec, seção 6):** `completed` quando o `tool_result` de mesmo `tool_use_id` tem `is_error` falso ou ausente; `error` quando `is_error` é verdadeiro; sem resultado ainda (ou interrompido), `running`.
- **Pulam:** `user` com `isMeta`, `isCompactSummary` ou `isVisibleInTranscriptOnly`; `attachment`; `queue-operation` e `last-prompt` (trazem texto de prompt fora do fio); todos os `api-request*`.
- **`encode_project_dir`:** `re.sub(r"[^A-Za-z0-9]", "-", path)`, sem colapsar sequências, confirmado nos 50 arquivos. Caminho longo com hash: não visto, o leitor continua tolerante (pasta que não bate = vazia).
- **Para o code-spec (não editado):** os TBD ligados à 1.1 (seção 6, primeiro item e a linha de 4.1) ficam fechados com os nomes acima: `message.content[].type` em `text`/`thinking`/`tool_use`/`tool_result`, `tool_use_id`, `is_error`, estado `completed`.

## 1.3 `../cloud-agent`, `409` e `status` `finished` (só leitura)

- O app **não lê o corpo do `409`** das rotas locais (`FoldersResponse.kt`): decide só pelo status e usa texto próprio. Criar run (`POST /runs`): `409` → `NoPlatformKey` → «Sem chave gravada, uma run local não começa.». Continuar (`send`): `409` → `Busy` → «Já existe uma run.». Cancelar: `409` → `NotRunning` → «Essa run já não pode ser cancelada.». (`409` com código `agent_busy`/`run_not_cancellable` é o caminho do Cursor Cloud, não o local.)
- A lista usa `status`; `finished` mostra «Terminada» (`conversationStatusLabel`). O compositor só fica ocupado com `running`, então numa conversa `finished` o envio fica habilitado e cairia no `409` → «Já existe uma run.».
- Efeito em D6: a frase «somente leitura» do `409` não chega ao chat. O ADR-006 (item 8) proíbe mudar o Android. Decisão da pessoa (2026-12-19): **mudar o `cloud-agent`** numa change própria, depois desta: mostrar o corpo do `409` e desabilitar o envio na conversa de espaço com extensão. Exceção ao ADR-006 item 8 registrada no ADR-007 (item 6). Esta change entrega só o `409` com a frase no corpo. Pendente: abrir essa change no app (`/opsx-propose` em `../cloud-agent`).

## 1.2 Spike da extensão (automatizado, 2026-12-19)

Feito numa pasta de teste, com `--user-data-dir` e `--extensions-dir` próprios, `HOME` trocado (nada do `~/.claude` nem do espaço real foi tocado), sem login e sem conta, runtime falso em `127.0.0.1` respondendo `GET /espaco` (`claude-extension`) e `GET /extensao` (`installed`), Code-OSS 1.151 do clone e extensão `Anthropic.claude-code` 2.1.353 (e 2.1.350 para a troca de versão), `linux-x64`, do Open VSX. Uma extensão de sonda, fora do repositório, lia `vscode.window.tabGroups` e executava comandos. O que depende do login do plano ficou para a pessoa (último bloco). Capturas ficam fora do repositório.

**Ambiente da janela de teste (achado lateral).** A janela herda o ambiente de quem a lança. Lançada de dentro de uma sessão do Claude Code, ela herdou `CLAUDE_CODE_*` e `CLAUDECODE` (inclusive o socket e o token de mensagens da sessão de fora) e o processo nativo da extensão os recebeu. Corrigido no teste tirando `CLAUDE*`, `ANTHROPIC*` e `CURSOR*` do ambiente. Para a 3.6: `window_environment` do espaço com extensão deve tirar do ambiente herdado também `CLAUDE_CODE_*` e `CLAUDECODE`, não só `ANTHROPIC_API_KEY` e `ANTHROPIC_AUTH_TOKEN`.

### 1. O grupo criado (medido)

- **Ids reais dos comandos** (`contributes.commands`): `claude-vscode.editor.open` (Open in New Tab), `claude-vscode.editor.openLast` (Open), `claude-vscode.primaryEditor.open`, `claude-vscode.newConversation` (New Session), `claude-vscode.sidebar.open`, `claude-vscode.window.open`. Todos existem; `CLAUDE.openLast` e `CLAUDE.newConversation` de `extension.js` estão certos. A extensão **não abre nada sozinha** ao ativar: a aba só aparece depois de um comando.
- **`viewType` real da aba:** `mainThreadWebview-claudeVSCodePanel` (classe `WebviewEditorTabInput`); `isClaudeTab` (`endsWith("-claudeVSCodePanel")`) casa.
- **A extensão não ativa em Restricted Mode** (`capabilities.untrustedWorkspaces.supported: false`). Com a pasta não confiável, o guardião cria o layout (2 grupos vazios, o segundo travado) e `openLast` não faz nada (comando inexistente, erro engolido). A aba aparece sozinha depois de «Trust» (o guardião reage a `onDidChangeTabs`), sem recarregar a janela.
- **Com o guardião (extension.js atual) e as 4 settings do espaço, 10 s após a ativação:** **3 grupos**: coluna 1 vazia (Visualizador), coluna 2 vazia **e travada** (a do guardião), coluna 3 **travada** com a aba `Claude Code`. Estável aos 10 s e aos 30 s. É a captura da pessoa, reproduzida: sidebar de 720 px, editor de 720 px com os 3 grupos (220 + 220 + 280).
- **Sem o guardião** (`workspaceAgent.rightHalf` diferente de `claudeEditor`; o runtime e o resto ficam): 1 grupo vazio; depois de `openLast`, **1 grupo travado** com a aba. A extensão se apropria do único grupo vazio e o trava sozinha (`workbench.action.lockEditorGroup` ao a aba ficar ativa).
- **Causa dos 3 grupos:** a extensão só reaproveita um grupo se ele já tem aba do Claude ou se é o único grupo. Com 2 grupos e nenhum com aba do Claude, ela cria o **próprio** grupo à direita (`startClaudeGroup`) e o trava. Repetido com o grupo 2 vazio, **destravado** e focado: também criou o 3º. Ou seja, `setEditorLayout` 50/50 + `lockEditorGroup` do guardião deixa um grupo vazio travado de sobra. Hipótese confirmada.
- **`newConversation`, `editor.open`, `editor.openLast`, `primaryEditor.open`** (guardião ligado, 3 grupos): todos abrem a aba no **grupo 3** (o da extensão); nenhum grupo novo; grupo 4 não surge. Com o foco no grupo da esquerda, `newConversation` também vai para o grupo da extensão. A lista de Sessions (webview `claudeVSCodeSessionsList`) não foi clicada: precisa de sessão real e clique dentro do webview; pelo pacote, escolher sessão chama o mesmo `createPanel` da nova conversa, que procura primeiro o grupo que já tem aba do Claude. **Não medido** diretamente.
- **Abrir arquivo com o grupo travado focado** (`vscode.open`, 2 grupos: Visualizador vazio à esquerda + grupo Claude travado): o arquivo abre no grupo da esquerda, sem código nosso (regra do VS Code para grupo travado).
- **Fechar a última aba do Claude** num grupo travado de 2 grupos: o grupo Claude some (fica 1 grupo, o da esquerda); `openLast` reabre nesse grupo único e o trava; falta recriar o Visualizador à esquerda (`workbench.action.newGroupLeft`).
- **Ordem que dá 2 grupos (a desejada):** `openLast` com 1 grupo (a extensão cria e trava) e depois `workbench.action.newGroupLeft`: resultado `[grupo vazio destravado | grupo Claude travado]`, 360 + 360 px na metade esquerda, e `newConversation` continua indo para o grupo Claude mesmo com o foco no da esquerda.

### 2. `CLAUDE_CONFIG_DIR` (medido, sem login)

- **Só no ambiente da janela** (`CLAUDE_CONFIG_DIR=<conta1>`): os processos nativos `claude` (`auth status --json` e o do painel) têm a variável em `/proc/<pid>/environ`; o shell do terminal integrado também. Tudo o que a extensão grava sem login (`.claude.json`, `ide/`, `backups/`, `sessions/`, `plugins/`, `.last-cleanup`) foi para `<conta1>/`; **nada** em `~/.claude` (o `HOME` de teste ficou sem `.claude`). **Funciona.**
- **Só em `claudeCode.environmentVariables`** (`settings.json` de usuário): os processos nativos recebem a variável (`auth status` e o do painel) e gravam `.claude.json`, `backups/`, `sessions/` em `<conta2>/`, mas **o terminal integrado não recebe** e **o próprio host da extensão grava o lock do IDE (`ide/<porta>.lock`, com `workspaceFolders`) e `backups/`, `sessions/` e `.claude.json` também em `~/.claude`** (a pasta padrão). Ou seja, vaza para a conta padrão e o `claude` do terminal não acha o IDE da conta certa. **Não serve sozinho.**
- **Conclusão para D5:** vale o ambiente da janela (passo 1); a variável em `claudeCode.environmentVariables` é redundante com ele e, sozinha, não basta. Sem recuo para «uma conta por máquina». Fica **sem medir**, por depender de login: onde o login (`.credentials.json`/Keychain) e `projects/<cwd>/*.jsonl` são gravados, e se o login persiste entre `--user-data-dir` diferentes (com a variável do ambiente é de esperar `<conta>/.credentials.json`; a pessoa confirma).
- Observação: o processo do painel, sem login, rodou com `cwd` na pasta `globalStorage/<extensão>/untrusted-start` em alguns lançamentos e na pasta do workspace em outros (a extensão «retém» hooks e MCP até o `claude` confiar na pasta). Não deu para fixar a regra sem login.

### 3. Versão nova por cima com a janela aberta (medido)

- **Nome da pasta:** o Code-OSS **não** exige o sufixo `-linux-x64`. Instalar o `.vsix` pela API (`workbench.extensions.installExtension`) gera `anthropic.claude-code-2.1.350` (sem sufixo, sem a plataforma); a pasta que `gallery.py` extrai, `Anthropic.claude-code-<versão>` (com `A` maiúsculo, do `publisher`), carrega normalmente e o `extensions.json` grava `relativeLocation` com essa grafia e o `identifier.id` em minúsculas.
- **Sem `extensions.json` prévio:** o Code-OSS o cria na subida a partir das pastas encontradas; o runtime **não precisa** escrever o arquivo.
- **Com a janela aberta, pasta nova ao lado (`.part` e `rename`):** em ~20 s o Code-OSS **notou a pasta sozinho**, **reescreveu o `extensions.json` com a nova versão** e gravou `.obsolete` com a antiga; nada de aviso na tela. A janela **segue na versão antiga** (novos processos nativos saem do caminho `…-2.1.350`) até `workbench.action.reloadWindow`; depois do reload, só a nova (`…-2.1.353`). Reabrir a janela dá o mesmo.
- **Achado que contradiz o plano (3.3 e o cenário «Atualização com a janela aberta»):** com a janela rodando a 2.1.350, **apagar a pasta antiga** (o que `remove_older` faz logo depois de extrair a nova) faz o **próximo painel falhar**: «Claude Code couldn't load — `webview/index.js` could not be fetched» (o painel da janela carrega o webview da pasta da versão carregada). O Code-OSS também não apaga a pasta antiga sozinho (fica marcada em `.obsolete`). Logo, **a pasta anterior só pode ser removida quando nenhuma janela a usa**: depois de a janela do espaço fechar/recarregar, ou na próxima subida do runtime com o espaço sem janela. Ajuste proposto em «Para a implementação».

### 4. Raiz de `cwd` com várias raízes e Workspace Trust (medido em parte)

- **Várias raízes** (`.code-workspace` com `ws4` e `ws3`, nessa ordem): o processo nativo `claude auth status --json` rodou com `cwd` = **a primeira pasta** (`ws4`); o `.claude.json` da conta só ganhou entrada de projeto para a primeira pasta; a extensão usa `workspaceFolders[0]` também para a lista de sessões (`sessionListScopeRoot`). Pela regra de `encode_project_dir`, o leitor deve olhar a pasta codificada da **primeira raiz**. O `cwd` do processo de uma conversa real não foi medido (sem login ele roda em `untrusted-start`).
- **Workspace Trust:** não aparece diálogo modal; aparece o banner «Restricted Mode is intended for safe code browsing. Trust this folder to enable all features. [Manage] [Learn More]» e a barra de status «Restricted Mode». «Manage» abre o editor «Workspace Trust» com o botão «Trust» (Ctrl+Enter); «Trust» confiou na pasta (ou no workspace com todas as raízes e o `.code-workspace`) e ativou a extensão **sem recarregar**. Capturas no scratch: `4-trust-editor.png` (pasta), `4-multi-restricted.png`, `4-multi-trust-editor.png` (várias raízes). A confiança fica no `--user-data-dir` e vale por pasta.
- **Efeito:** a primeira janela de cada pasta nova de um espaço com extensão fica sem o Claude até a pessoa confiar. O app não grava nenhuma confiança (nenhuma chave `security.workspace.trust.*` em `copy_store.py`). **Decisão pendente** (da pessoa): deixar o aviso padrão, ou o app marcar as pastas do espaço como confiáveis (a pessoa as escolhe no Início), ou `security.workspace.trust.enabled: false` no espaço com extensão. Até lá, o guardião precisa tolerar «extensão ainda não ativa» (ele tolera: cria o layout e reage a `onDidChangeTabs`).

### 5. O que a extensão do workspace trava sozinha e o mínimo do fork

- **Dá para (só com `extension.js`):** achar o grupo Claude (aba `…claudeVSCodePanel`), devolver aba do Claude solta, tirar aba alheia do grupo, reabrir com `openLast`, recriar o grupo Visualizador à esquerda (`newGroupLeft`), e a regra de abrir arquivo fora do grupo travado já é do VS Code.
- **Não dá para pôr o grupo Claude na metade direita da tela só com `setEditorLayout`/`tabGroups`:** a parte do editor do fork ocupa só a metade esquerda (`balance()` dá a ela `leftWidth`, 720 de 1440 px) e a metade direita é a barra auxiliar. Medido: `workbench.action.closeAuxiliaryBar` foi **desfeito** (a barra continua em 720–1440 px; `onDidChangePartVisibility` a reabre), e, com 2 grupos em `setEditorLayout` 50/50, eles dividem os 720 px da esquerda. Por isso a captura da pessoa mostra tudo na metade esquerda e a direita vazia (a vista `workspaceAgent.chat` não é registrada nesse modo).
- **Mínimo no clone** (`shell.contribution.ts`, modo `claudeEditor` lido de `workspaceAgent.rightHalf`): (a) não forçar nem reabrir a barra auxiliar neste modo (o `onDidChangePartVisibility` e o `setPartHidden(false, AUXILIARYBAR_PART)` de `showPane`/`arrange`); (b) `balance()` dar ao editor a largura inteira e não só `leftWidth`; (c) `showPane` não esconder a parte do editor (`setPartHidden(!viewer, EDITOR_PART)`) e encolher só o grupo da esquerda quando um painel abre; (d) `onWillOpenEditor` não chamar `showViewer()` para editor que seja aba do Claude (webview com `viewType` terminando em `claudeVSCodePanel`). O resto fica na extensão.
- Observado: com `rightHalf` fora de `claudeEditor`, a vista da extensão na barra auxiliar (`claudeVSCodeSidebarSecondary`) aparece na metade direita; não é o caminho escolhido (D4), mas mostra que a extensão também cabe ali.

### 6. Ajuste proposto ao guardião (não implementado)

Não criar nem travar grupo próprio; deixar a extensão criar e travar o dela, e só vigiar. Roteiro medido:

1. Sem aba do Claude em nenhum grupo: `claude-vscode.editor.openLast` **com o layout intocado** (1 grupo → a extensão o usa e o trava). Nada de `setEditorLayout`, `focusSecondEditorGroup` nem `lockEditorGroup`.
2. Com aba do Claude e só 1 grupo (o do Claude): `workbench.action.newGroupLeft` (cria o Visualizador vazio à esquerda, sem travar); 50/50 sai sozinho.
3. Aba do Claude fora do grupo que tem as abas do Claude: devolver (`moveEditorToLastGroup` já cobre a ordem [Visualizador, Claude]); aba alheia no grupo Claude: `moveEditorToFirstGroup`; manter as duas regras de hoje, relendo `tabGroups` a cada passada e com o freio de 6/5 s.
4. «Grupo Claude» = o grupo com aba `…claudeVSCodePanel` (não «o último grupo»): evita o caso de grupo vazio sobrando.
5. Se `openLast` falhar por a extensão ainda não ativar (Restricted Mode, ativação tardia), esperar `onDidChangeTabs`/o retry de 2 s sem criar grupos antes: criar o Visualizador só depois de a aba existir (passo 2). Assim o estado sem a extensão fica em 1 grupo, e não em 2 vazios.

Isso dá 2 grupos (Visualizador, Claude travado) em vez de 3. O posicionamento na metade direita continua dependendo do fork (bloco 5).

### Para a implementação (resumo do que mudar, sem editar agora)

- `extension.js` `createGuardian`/`pass`: passos 1 a 5 acima; `CLAUDE.layout`, `focusGroup` e `lockGroup` saem do caminho de criação; `CLAUDE.lockGroup` pode ficar só para um grupo Claude que apareça destravado.
- `extension_install.py:138` `remove_older`: não apagar a pasta anterior com janela aberta (item 3); apagar só na subida seguinte do runtime sem janela do espaço, ou deixar para o Code-OSS (`.obsolete`).
- 3.6: `window_environment` com o ambiente da janela (já planejado); tirar também `CLAUDE_CODE_*` e `CLAUDECODE`; **não** usar `claudeCode.environmentVariables` (sozinho vaza para `~/.claude` e não chega ao terminal).
- Workspace Trust: decidir o comportamento (item 4); sem isso, a janela abre sem o Claude.

### Fica para a pessoa (não automatizável)

- Login do plano no painel e se ele **persiste entre `--user-data-dir` diferentes** com a mesma `CLAUDE_CONFIG_DIR` (e se é isolado com outra); onde `projects/<cwd>/*.jsonl` e o login ficam de fato.
- `cwd` do processo da conversa com várias raízes depois do login; a lista de Sessions abrindo aba no grupo Claude (clique real).
- Decisão sobre o Workspace Trust do espaço.

## 1.2 Teste manual (2026-12-19)

Feito pela pessoa na janela real do espaço «Inova (Workspace)», conta isolada `contas-claude/claude-inova/`, extensão logada. Do conteúdo da conta só foram olhados nomes de arquivos e pastas.

- item 1 — ok: o login continua depois de fechar e reabrir o espaço.
- item 2 — ok: login em `<conta>/.credentials.json` e sessões em `<conta>/projects/<dir codificado>/`; nada em `~/.claude`. Outros nomes na conta: `.claude.json`, `ide/`, `sessions/`, `session-env/`, `shell-snapshots/`, `backups/`, `cache/`, `plugins/`, `skills/`, `state/`, `policy-limits.json*`, `remote-settings.json*`.
- item 3 — ok: com várias raízes, o `cwd` da sessão nova é a primeira raiz (`…/Desenvolvimento/Pessoal/Projetos`). Pastas em `projects/`: `-home-matheus-eduardo-Desenvolvimento-Pessoal-Projetos` e `-home-matheus-eduardo-Desenvolvimento-Trabalho-Inova`, no formato de `encode_project_dir`.
- item 4 — ok: um clique no painel Sessions abre a sessão na aba do Claude à direita, sem grupo a mais e sem a esquerda vazia.
- item 5 — ok: Workspace Trust segue o comportamento padrão (banner de Restricted Mode e «Trust»). A pessoa aceitou o resultado.
- item 6 — ok: cada ícone da faixa e o Visualizador seguido de Search abrem o painel à esquerda, com o Claude à direita, sem vazio e sem grupo a mais.
- item 7 — ok: a extensão instalada nos espaços é `Anthropic.claude-code-2.1.353`, a última no Open VSX.
- item 8 — ok: o botão «+» usa a mesma aba. Fechar e reabrir pelo ícone funciona, e a aba continua travada.
