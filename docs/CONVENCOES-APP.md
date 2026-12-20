# Convenções

**Data:** 2026-12-01  
**Atualizado:** 2026-12-20  
**Estado:** aceite

Decisões já tomadas. Mudança de fundo atualiza este arquivo e, se alterar stack ou canal, um ADR.

Fonte: [visão](01-visao-e-escopo.md), [requisitos](02-requisitos.md), [arquitetura](03-arquitetura-e-stack.md).

## Repositório

- Este repositório é o `workspace-agent`. O app irmão é `../cloud-agent`. Os dois têm git próprio.
- Licença Apache-2.0. Público.
- Código em `src/workspace_agent/`. Teste em `tests/`.
- Nunca commitar `CURSOR_API_KEY`, o segredo do processo, credencial do túnel, `.env` nem token da bridge.
- Commit em `main` é permitido. Push de `src/` e `tests/` só se for pedido. Push de `docs/` e `openspec/` faz parte do fluxo, quando o remoto existir.
- Mensagens em português, Conventional Commits.
- O Husky já está na raiz. O pre-commit roda o Prettier e o ESLint `--fix` nos JS staged; o restante formatado pelo Prettier permanece. O Python fica no pytest. O gancho da mensagem recusa commit fora desse padrão.

## Stack

- Python com dois SDKs: `cursor-sdk`, o padrão, e `claude-agent-sdk`, que entra pela conta Claude (ADR-005). O provedor fica fixo no espaço (ADR-006). O que a pessoa abre é um aplicativo: a janela Code-OSS (`code-oss`) e o runtime sobem e encerram juntos. O código do workbench é o clone em `Remote-Agent/code-oss`. Os dois gits continuam separados. A janela tem a faixa de ícones e duas metades da mesma largura: a esquerda troca o painel e o chat fica. Arquivos e Source Control ocupam essa metade inteira, e abrir um arquivo leva ao Visualizador. Source Control é a nativa do Code-OSS. A worktree fica no chat. O tema gravado em Temas é o que a janela abre. Detalhes lê o consumo do período na conta. Configurações é o último ícone e mostra um indicador até o primeiro dado. No espaço com extensão (`claude-extension`, [ADR-007](adr/ADR-007-extensao-claude.md)) não há o chat do workspace: o chat é a aba da extensão `Anthropic.claude-code`, travada à direita, e `workspaceAgent.chat` não aparece. O que segue sobre o chat vale para os outros espaços. O chat desta metade é o das conversas nascidas neste processo: abas, histórico, modos, modelos (com parâmetros), Context Usage, Voice Input, Start voice chat e os tipos de mensagem (markdown, imagem, pensamento, plano, pergunta e ferramenta). A transcrição da voz corre no processo (`speech.py`); o Code-OSS libera `media`/`microphone` no webview. Com a run em curso na conversa em foco, enviar chama `steer` e Parar cancela só essa, e só depois de o SDK confirmar (sem confirmação no prazo, 504 e a run segue). Noutra aba, enviar abre outra run. O erro da run é o aviso acima do compositor, o mesmo componente do aviso de limite (largura do compositor, sem fundo vermelho), com o motivo do SDK, «Tentar de novo» e «Copiar pedido (id)»; fica gravado com a conversa até a pessoa dispensar. Sem alcançar o processo, a extensão faz a tela mostrar «Reconectando…» no fio e, depois de falhas repetidas, o aviso «Falha de conexão». Envio que não chegou devolve o texto ao compositor. O Context Usage só conta o que tem fonte (chars/4, por isso o «~»): `~Skills` (a listagem `nome: resumo` que a run recebe) e `~Conversation` (user, assistant, thinking e tool, sem as linhas `status`); `~Rules` fica fora porque o projeto não envia regras ao Cursor, e `~Summarized conversation` entra na fase 2. Não há constante de system, ferramentas, subagents nem MCP. O limite vem só do parâmetro `context` do modelo; sem ele (Auto e a maioria) o menu mostra «~N tokens» sem percentual, a barra some e o anel fica vazio. O espaço Claude segue sem número, e sem mensagem do usuário na conversa o menu diz «Sem uso ainda». O texto digitado e não enviado em cada aba (rascunho) fica só no webview, com `vscode.getState/setState` (debounce de 300 ms, TTL de 24 h, no máximo 20 entradas, com a época do processo porque `draft-N` reinicia); sai ao fechar a aba ou ao enviar, e não vai ao backend, ao celular, a `conversations.json` nem aos logs. Toda chamada ao SDK tem prazo, a bridge morta é relançada (só `cancel` e a falha antes do envio repetem) e o lock do listener não fica preso em E/S do SDK; os prazos da extensão são maiores que os do backend. O MCP stdio da run leva o ambiente da sessão gráfica do processo. O comando `/` no fio é chip amarelo; links seguem `textLink` do tema. Cada conversa fica na pasta e na conta em que nasceu. Fechar grava `conversations.json` sem chave, segredo ou token. O celular lista, continua e para essas conversas pela mesma API. Ao subir de novo, a continuação chama `resume` com o agente já salvo. O chat já aberto no Cursor não entra. A pergunta com alternativas segura a run no chat. A escuta que a entrega ao celular fica em `skills-na-run`. O celular continua cliente da mesma API. Só entram esses dois SDKs. Não há página local: a escuta em `127.0.0.1` serve só a janela, e a run aparece só no chat da janela e no celular. O desenho permanece. A galeria consulta o Open VSX e grava a cópia em `editor/extensions`. A Worktree da faixa é a do Cursor, na pasta escolhida: checkout isolado, `/worktree`, `/apply-worktree`, `/delete-worktree` e `/best-of-n`. A largura arrastada de Arquivos fica no perfil. Cada extensão mostra o ícone da ficha no Open VSX. Logs lista a ação mais recente primeiro, sem chave, segredo, URL do túnel nem prompt. A barra de estado fica em 22 px e `#007ACC`. Detalhes tem Trocar e Apagar sem mostrar a chave. Skills separa editor, plugin, agente e a pasta da pessoa; a run recebe as ligadas. Repositórios liga várias contas por serviço. MCP e plugins entram na run só os ligados da conta em uso. `comandos-do-editor` vem a seguir.
- Espaços ([ADR-006](adr/ADR-006-espacos.md)), implementados pela change `espacos`. Valem no lugar das frases anteriores sobre pasta e conta trocadas por dentro, conversa «na pasta e na conta em que nasceu» e «Fechar grava `conversations.json`»: a conversa fica no espaço, cada mudança grava, Apagar conta vai para o Início, MCP e plugins são os do espaço e a Worktree age nos diretórios do espaço. Sem `--espaco <id>` e sem `--inicio`, o processo sai com erro de uso (código 2). O Início é janela própria (`--inicio`); o guia (`python -m workspace_agent.guia`) é um por máquina e fica no ar sem janela. O a pessoa abre é um espaço: nome, uma conta fixa e um ou mais diretórios. Cada espaço é um aplicativo: janela Code-OSS e runtime Python no mesmo tempo de vida, com lock por espaço. Abrir de novo traz a janela que está aberta. O escopo do runtime é constante. A janela não troca de pasta nem de conta: saem a aba Pastas, o seletor de pasta, a troca de conta e o `vscode.openFolder` no meio da janela. A aba de conta é Detalhes: a conta do espaço, o consumo do período e Trocar, que renova a chave da mesma conta. Adicionar, Sair e Apagar conta ficam em Contas, no Início. Os dados do espaço ficam em `espacos/<id>/`: conversas, MCP, plugins, repositórios, skills ligadas, modelo, worktrees e `editor/` com as extensões. `accounts.json`, `browser/<id>/`, as skills da máquina e `pessoal/` são compartilhados. A skill de um plugin segue o plugin. A run abre com `cwd` na raiz principal e `dirs` nos outros diretórios. A janela abre o `<nome>.code-workspace` do espaço e mostra o nome e a cor dele na barra. `conversations.json` é gravado a cada mudança, de forma atômica. O guia é o dono da porta 8765, do segredo do celular e do túnel, um por máquina; o Início mostra a seção Celular. O runtime do espaço escuta só em `127.0.0.1` com credencial interna. O celular vê os espaços como pastas, pelo mesmo contrato, e nada muda no Android: a lista de conversas vem agrupada por espaço, a lista de modelos é a união dos espaços, a escolha do celular vale para chat novo sem mudar o modelo do editor, e o chat existente mantém o seu modelo. Nenhum espaço nasce sozinho na migração: os dados antigos entram nos espaços que a pessoa cria com a mesma conta e o mesmo diretório. Estas frases do parágrafo acima deixaram de valer: «Cada conversa fica na pasta e na conta em que nasceu» (passa a ser «no espaço em que nasceu»), «Fechar grava `conversations.json`» (passa a ser «cada mudança grava»), «Detalhes tem Trocar e Apagar» (Apagar vai para o Início), «MCP e plugins entram na run só os ligados da conta em uso» (passa a ser «do espaço») e «A Worktree da faixa é a do Cursor, na pasta escolhida» (passa a ser «nos diretórios do espaço»).
- A bridge permanece em `127.0.0.1`.
- Não instalar biblioteca por se.

## Specs

Uma change por vez. Pasta: `openspec/changes/<nome>/`

- `proposal.md`, `design.md`, `specs/<capacidade>/spec.md`, `tasks.md`
- `code-spec.md` antes de implementar. Modelo em [TEMPLATE-CODE-SPEC.md](TEMPLATE-CODE-SPEC.md). Sem caminho lido, `TBD`, e a implementação não começa.

Issue no repositório público `Matheus-Azevedo/workspace-agent`. A ponte no `tasks.md`: `<!-- github-issue: Matheus-Azevedo/workspace-agent#N -->`.

O comando é `/opsx-issues`. Falha do `gh` não bloqueia.

## Código

- Domínio sem SDK, sem socket e sem segredo.
- Um caso de uso por ação.
- Identificadores em inglês. Docs e commits em português.
- Mudança em código inclui teste.
- Não implementar Remote Control.

## Testes

- pytest, SDK falso, sem rede. O fake (`tests/fake_sdk.py`, `fake_claude.py`, `fake_ports.py`) cobre usage, events com offset, get_run, summarize e fork/rewind.
- Cada cenário WHEN/THEN tem um teste nomeado no `code-spec.md`.
- `testar` roda `pytest`. `prosseguir` commita e arquiva. O push do código não faz parte do fluxo.
