# Convenções

**Data:** 2026-12-01  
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

- Python e `cursor-sdk`. O que a pessoa abre é um aplicativo: a janela Code-OSS (`code-oss`) e o runtime sobem e encerram juntos. O código do workbench é o clone em `Remote-Agent/code-oss`. Os dois gits continuam separados. A janela tem a faixa de ícones e duas metades da mesma largura: a esquerda troca o painel e o chat fica. Arquivos e Source Control ocupam essa metade inteira, e abrir um arquivo leva ao Visualizador. Source Control é a nativa do Code-OSS. A worktree fica no chat. O tema gravado em Temas é o que a janela abre. Detalhes lê o consumo do período na conta. Configurações é o último ícone e mostra um indicador até o primeiro dado. O chat desta metade é o das conversas nascidas neste processo: abas, histórico, modos, modelos (com parâmetros), Context Usage, Voice Input, Start voice chat e os tipos de mensagem (markdown, imagem, pensamento, plano, pergunta e ferramenta). A transcrição da voz corre no processo (`speech.py`); o Code-OSS libera `media`/`microphone` no webview. Com a run em curso na conversa em foco, enviar chama `steer` e Parar cancela só essa. Noutra aba, enviar abre outra run. O MCP stdio da run leva o ambiente da sessão gráfica do processo. O comando `/` no fio é chip amarelo; links seguem `textLink` do tema. Cada conversa fica na pasta e na conta em que nasceu. Fechar grava `conversations.json` sem chave, segredo ou token. O celular lista, continua e para essas conversas pela mesma API. Ao subir de novo, a continuação chama `resume` com o agente já salvo. O chat já aberto no Cursor não entra. A pergunta com alternativas segura a run no chat. A escuta que a entrega ao celular fica em `skills-na-run`. O celular continua cliente da mesma API. Sem outro SDK. Não há página local: a escuta em `127.0.0.1` serve só a janela, e a run aparece só no chat da janela e no celular. O desenho permanece. A galeria consulta o Open VSX e grava a cópia em `editor/extensions`. A Worktree da faixa é a do Cursor, na pasta escolhida: checkout isolado, `/worktree`, `/apply-worktree`, `/delete-worktree` e `/best-of-n`. A largura arrastada de Arquivos fica no perfil. Cada extensão mostra o ícone da ficha no Open VSX. Logs lista a ação mais recente primeiro, sem chave, segredo, URL do túnel nem prompt. A barra de estado fica em 22 px e `#007ACC`. Detalhes tem Trocar e Apagar sem mostrar a chave. Skills separa editor, plugin, agente e a pasta da pessoa; a run recebe as ligadas. Repositórios liga várias contas por serviço. MCP e plugins entram na run só os ligados da conta em uso. `comandos-do-editor` vem a seguir.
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

- pytest, SDK falso, sem rede.
- Cada cenário WHEN/THEN tem um teste nomeado no `code-spec.md`.
- `testar` roda `pytest`. `prosseguir` commita e arquiva. O push do código não faz parte do fluxo.
