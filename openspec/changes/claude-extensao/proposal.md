## Why

A conta Claude da `claude-na-run` usa a chave da API do Console da Anthropic, que é paga à parte. A conta que a pessoa tem é a do plano da empresa (claude.ai): o Console dessa organização mostra crédito `$0.00` e nenhum método de pagamento, e o plano não paga a API. Um app de terceiro também não pode oferecer o login do claude.ai. O único caminho para usar o plano dentro deste aplicativo é a extensão oficial do Claude Code (`Anthropic.claude-code`), que faz o login do plano no próprio painel dela.

Esta change cria um segundo tipo de espaço Claude: o espaço com a extensão. Nele, a extensão é o chat, fixa na metade direita da janela, e o celular só lista e lê as conversas dela.

**Depende de `claude-na-run`** (ainda não mesclada): usa o campo `provider` por conta em `accounts.json` e fixo em `espaco.json`, a escolha do provedor em Adicionar conta e a variante Claude de Detalhes. Exige também mudança no fork `../code-oss` (`shell.contribution.ts`, layout das duas metades), com git próprio. Apoia-se na mesma issue da `claude-na-run`, a #22.

Rastreio: RF-004, RF-007, RF-010, RF-011, RNF-001, RNF-003, RNF-004, RNF-005.

## What Changes

- Adicionar conta, em Contas e em Novo espaço, ganha um terceiro método: «Extensão do Claude», ao lado de Cursor e de Claude com chave de API. Cada conta de extensão é uma pasta de configuração do Claude Code (`CLAUDE_CONFIG_DIR`): a «conta padrão da máquina» aponta para o `~/.claude` que já existe, e as outras são pastas isoladas que o app cria em `contas-claude/<id>/`, na raiz de dados compartilhada. Pode haver várias contas Claude na máquina, e vários espaços podem usar a mesma. A conta pede só o nome (e, se ainda não houver, se é a conta padrão). Não tem chave, e-mail nem conferência na Anthropic. Os dois métodos Claude convivem.
- `accounts.json` e `espaco.json` aceitam o provedor `claude-extension`. O provedor continua fixo no espaço (ADR-006). Um espaço `claude-extension` tem conta sem chave e abre normalmente.
- O app instala sozinho a extensão `Anthropic.claude-code`, do Open VSX, em `espacos/<id>/editor/extensions`, sempre na última versão estável e no pacote da plataforma desta máquina (`linux-x64`), e a mantém atualizada: o runtime confere a versão nova ao subir e a cada 24 h, e ela vale ao reabrir a janela. Sem rede, o espaço nasce e a instalação fica para tentar de novo; na atualização, a versão instalada continua. Logs registra a versão instalada.
- Na janela de um espaço com extensão, o chat do workspace sai e a extensão abre como **aba do editor** (a tela dela com a faixa de abas, várias conversas lado a lado e o botão de nova conversa), num grupo de editor **travado** na metade direita, onde hoje fica o chat. A pessoa não fecha essa área nem arrasta as abas para fora: fechar a última aba reabre a conversa e a aba arrastada volta. Nova conversa abre nova aba no mesmo grupo. Os arquivos que a pessoa abre continuam indo para o Visualizador, na metade esquerda, e os atalhos da faixa trocam só a metade esquerda. Travar o grupo exige mudar o layout das duas metades no clone `../code-oss`. `conversations.json`, os modos Agente e Plano, o seletor de modelo, a Worktree do chat e o menu `/` do workspace não existem nesse espaço.
- O workspace nunca toca em credencial da Anthropic: o login do plano é feito no painel da extensão, que o guarda na pasta da conta. A janela abre sem `ANTHROPIC_API_KEY` e `ANTHROPIC_AUTH_TOKEN` no ambiente e com `CLAUDE_CONFIG_DIR` na pasta da conta do espaço (sem a variável na conta padrão). Apagar uma conta tira só o registro; nunca apaga a pasta nem o `~/.claude`.
- Detalhes, na janela, e a linha da conta em Contas, no Início, mostram uma explicação curta: gasto, plano, uso da sessão (5 h) e semanal (7 dias) e o e-mail ficam no painel da extensão, em «Account & Usage», «View details». Sem chave, sem Trocar, sem chave Admin e sem gasto estimado. Detalhes tem o botão «Abrir o painel do Claude», que leva ao grupo Claude da metade direita.
- As abas MCP e plugins e Skills mostram um aviso curto: neste espaço, a extensão usa a configuração da pasta da conta, e o que o workspace liga não se aplica.
- O celular vê o espaço com extensão como os outros, na mesma API, mas só lista e lê: as conversas vêm das sessões que a extensão grava em disco, lidas sem escrever nada, convertidas nas linhas do fio que o app já mostra. Criar, enviar, direcionar e parar nesse espaço respondem com o erro «somente leitura». A forma das respostas não muda.
- Um ADR novo (ADR-007) registra o desvio do ADR-005, item 1 («nunca pela extensão»), e da RNF-003 (leitura, só leitura, das conversas da extensão neste espaço).

## Non-goals

- Continuar, enviar, direcionar ou parar uma conversa da extensão, pelo celular ou pelo workspace. Fica para outra change, com spike de `claude -p --resume`.
- Dirigir o binário `claude -p` ou o `claude-agent-sdk` com o login do plano.
- Login, OAuth, assinatura ou qualquer credencial da Anthropic dentro do app. Uso por terceiros: esta integração é de uso pessoal, do dono, na máquina dele.
- Bedrock, Claude Platform on AWS, Vertex e Foundry.
- Mudar o espaço Claude com chave da `claude-na-run`.
- Levar MCP, plugins, skills, regras ou o menu `/` do workspace para a extensão.
- Escrever no `~/.claude` da pessoa ou nas pastas das contas (além de criar a pasta vazia), em `settings.json` do Claude Code ou nas sessões.
- Custo, uso, plano ou limites da conta mostrados pelo app nesse espaço.
- Mudar o provedor de um espaço que já existe.
- Mudança no app Android em `../cloud-agent`.

## Capabilities

### New Capabilities

- `claude-extensao`: conta e espaço com a extensão do Claude, instalação automática do Open VSX, o painel da extensão no lugar do chat, Detalhes e Contas sem chave, abas de configuração com aviso, leitura somente leitura das sessões da extensão e o celular só com listar e ler.

### Modified Capabilities

Nenhuma no nível de requisito. Os comportamentos de `chave`, `configuracoes-do-editor`, `chat-do-editor`, `extensoes-do-editor`, `janela-do-editor` e `celular` continuam como estão para os espaços Cursor e Claude com chave; o que vale só para o espaço com extensão fica nos requisitos ADDED de `claude-extensao`.

## Impact

- Código, sobre o que a `claude-na-run` deixar: `domain.py` (`PROVIDERS`), `copy_store.py`, `spaces.py`, `lobby.py` e `editor-extension/inicio.html` (método da conta, conta sem chave), `gallery.py` (pacote por plataforma e versão), `window.py` e `copy_store.py` (ambiente e `settings.json` do espaço), `editor-extension/extension.js` e `package.json` (chat escondido, foco no grupo Claude e o guardião das abas), e no clone `../code-oss` o modo `claudeEditor` de `src/vs/workbench/contrib/workspaceAgent/browser/shell.contribution.ts` (sem barra auxiliar, editor com dois grupos, grupo Claude travado à direita), `editor_settings.py` e `editor-extension/configuracoes.html` (Detalhes e avisos), `__main__.py`, `http.py` e `guide.py` (runtime sem porta de run e rotas do celular). Novos: `extension_sessions.py` (funções puras de sessão para o fio) e o leitor somente leitura das sessões.
- Dados: provedor `claude-extension` em `accounts.json` e `espaco.json`; a cópia da extensão em `espacos/<id>/editor/extensions`. Nenhum arquivo novo com segredo. `configDir` na conta de extensão e as pastas `contas-claude/<id>/` (criadas vazias, nunca apagadas pelo app). Leitura, sem escrita, de `<pasta da conta>/projects/`.
- Rede: download do Open VSX, já usado pela galeria.
- Design: variante «extensão» em `docs/design/inicio.html` (Contas, Adicionar conta, Novo espaço) e em `docs/design/editor.html` (Detalhes, metade direita, abas com aviso).
- Caderno: ADR-007; `CONVENCOES-APP.md`, `01-visao-e-escopo.md`, `02-requisitos.md` (RNF-003) e `03-arquitetura-e-stack.md`.
- Celular: mesma API, mesma forma de resposta; envio no espaço com extensão devolve erro de somente leitura.

## Riscos

- Política da Anthropic: o login do plano só pode acontecer no produto da própria Anthropic. O app não oferece login, não lê nem repassa credencial, e o uso é pessoal, na máquina do dono.
- O formato das sessões em `<pasta da conta>/projects/*.jsonl` não é documentado e pode mudar; uma atualização da extensão pode quebrar o leitor. Como a extensão segue sempre a última versão, isso pode acontecer a qualquer atualização. Mitigação: leitor tolerante (campo e linha desconhecidos ignorados, sessão não reconhecida marcada sem derrubar a lista), amostras sintéticas nos testes, versão em Logs e spike antes do código. Até o leitor ser ajustado, o celular pode não ler sessões novas; a conversa segue inteira na extensão.
- Uma atualização da extensão pode quebrar algo no Code-OSS; não há volta automática de versão.
- Vazamento entre contas: se a extensão no Code-OSS não respeitar `CLAUDE_CONFIG_DIR` (do ambiente da janela ou de `claudeCode.environmentVariables`), a janela de uma conta cai no `~/.claude` por engano e usa o login e as sessões de outra conta. Mitigação: spike antes do código, aviso do runtime quando aparecem sessões do espaço no `~/.claude`, e recuo para uma conta de extensão por máquina.
- A extensão roda num Code-OSS com Open VSX: o webview dela e o login podem não se comportar como no VS Code.
- Travar o grupo da direita custa mais que a barra lateral: exige mudar o layout no fork `../code-oss` e um guardião de abas na extensão do workspace. Fechar e arrastar não são impedidos, são desfeitos logo depois (a aba volta), e isso pode piscar.
- A extensão pode abrir abas num grupo novo, ou abrir diff e arquivo no grupo dela; o guardião devolve cada coisa ao seu grupo, com risco de disputa com a própria extensão.
- O Code-OSS lembra o layout dos grupos entre aberturas; o modo `claudeEditor` refaz os dois grupos a cada subida.
- A extensão não aceita workspace não confiável: a janela precisa ser confiada uma vez.
