## Context

`docs/design/editor.html` é a lei visual. O caderno em `docs/design/README.md` e a spec `janela-do-editor` já fecham o painel Worktree: é a worktree do Cursor na pasta escolhida, não as duas linhas fictícias do HTML. A galeria em `extensoes-do-editor` consulta o Open VSX. A listagem de Arquivos recolhe e volta por um ícone na barra do editor, antes de Open Changes. A janela aberta é o que conta. Um controle que só existe em `src/`, em `editor-extension/` ou num teste, e que a janela não mostra, falta.

Três faltas já estão nomeadas, antes de percorrer o resto da maquete. A revisão que se segue acrescenta o que a janela divergir, na hora, nesta change. `skills-na-run` e `comandos-do-editor` continuam nas changes delas.

## Goals / Non-Goals

**Goals:**

- Fazer a Worktree da faixa ser a worktree do Cursor na pasta escolhida.
- Guardar a largura que a pessoa deixou na aba de Arquivos.
- Mostrar, em cada extensão, o ícone da ficha dessa extensão no Open VSX.
- Registrar na spec e em `tasks.md` cada falta vista na janela, no momento em que aparece.

**Non-Goals:**

- Alterar `docs/design/editor.html`.
- Tratar `loja-api` e `loja-api-health` como rótulo fixo ou como o painel Worktree.
- Incluir a Agents Window do Cursor, o chat já aberto no Cursor, Remote Control, a nuvem do SDK, Bitbucket, Azure, o marketplace da Microsoft, Copilot, Agents ou a conta Microsoft.
- Mover para cá a escuta de `skills-na-run` ou a lista de `comandos-do-editor`.
- Juntar as árvores git de `workspace-agent` e `Remote-Agent/code-oss`.
- Enviar a chave da plataforma ao celular ou ao log. A bridge continua em `127.0.0.1`.

## Decisions

### A Worktree da faixa é a do Cursor

O painel abre na metade da esquerda, no ícone Worktree. É um checkout git isolado da pasta escolhida. A pasta principal permanece intocada até a pessoa trazer o resultado. No chat do editor, `/worktree` continua a conversa nesse checkout, `/apply-worktree` traz as alterações para a pasta principal, `/delete-worktree` remove o checkout e `/best-of-n` dá um checkout a cada modelo, sem disparar a run. A preparação lê `.cursor/worktrees.json`, nas chaves `setup-worktree`, `setup-worktree-unix` e `setup-worktree-windows`. Trocar a pasta em Configurações mostra só as worktrees dessa pasta. As duas linhas do HTML são dados fictícios. Uma lista de dois nomes não cumpre o painel. A Agents Window do Cursor fica de fora.

### A listagem de Arquivos guarda a largura

A aba lateral de Arquivos é a listagem em que a pessoa vê os arquivos. A borda dessa aba se arrasta. A largura deixada permanece ao sair para outro painel da faixa e voltar, ao recolher e abrir a listagem, e ao fechar e reabrir a janela. Recolher não descarta o valor guardado: ao voltar, a aba abre no tamanho escolhido. Voltar à largura inicial é falta.

### O ícone é o da ficha no Open VSX

Cada item em Instaladas, em Recomendadas e na busca mostra o ícone da ficha dessa extensão no Open VSX, o mesmo que a galeria mostra. O nome, uma linha e o estado Ativa ou o botão Instalar continuam. Uma marca geométrica, uma letra ou um placeholder não cumpre o ícone. A busca continua em `https://open-vsx.org`. `marketplace.visualstudio.com` não aparece. A lista não lê sozinha `~/.cursor/extensions` nem `~/.vscode/extensions`.

### Várias contas de repositório

`repositorios.json` guarda uma conexão por conta do Cursor, serviço e usuário. Conectar pergunta ao serviço quem é o dono do token (`api.github.com/user`, `gitlab.com/api/v4/user`). O mesmo usuário troca o token; outro usuário entra ao lado. A lista mostra uma linha `.account` por conexão e, no fim de cada serviço, a linha para conectar mais uma. Os repositórios de cada conexão são lidos sob pedido com o token dela e não ficam no disco. Sair tira a conta e, com ela, as conexões da lista e da run; o registro fica para o relogin, como já fica nas conversas. Apagar remove. GitLab é o `gitlab.com`.

### MCP e plugins

`mcp.json` guarda, por conta, o nome, o tipo, o comando com as variáveis ou o endereço com o cabeçalho, o acesso do login e o interruptor. O arquivo fica em `0600` quando há segredo, variável, cabeçalho ou acesso. O estado e o número de ferramentas vêm do próprio servidor: `initialize` e `tools/list` por stdio ou por HTTP. O endereço que responde 401 fica em precisa entrar. Entrar segue o login OAuth do MCP (metadados do recurso e do servidor de autorização, registro do cliente, PKCE), abre a página no perfil `browser/<id>` da conta em uso e recebe o retorno na escuta local. O plugin é uma pasta com `.cursor-plugin/plugin.json`: do marketplace (`cursor/plugins`, pesquisado pelo `marketplace.json`), de um repositório git clonado ou de uma pasta desta máquina. As skills do plugin entram em Skills e os servidores dele entram em MCP com o alcance Plugin. Remover apaga o registro; a cópia baixada sai, a pasta desta máquina fica. A run recebe `mcp_servers` com os servidores ligados da conta em uso, na criação, na retomada e em cada envio.

### Skills e pergunta na run

O SDK local não filtra skill por skill e, sem `setting_sources`, não descobre nenhuma. A run recebe uma ferramenta própria do processo (`custom_tools`) que lista as skills ligadas e lê o `SKILL.md` de cada uma. O interruptor é lido de `skills.json` quando a ferramenta responde; a desligada não aparece e não é lida. O prompt não leva a lista. O SDK local recusa a pergunta interativa nativa, por isso a pergunta com alternativas também é uma ferramenta própria: a run fica parada até a pessoa responder no chat, e a resposta volta como o resultado da ferramenta. A entrega dessa pergunta ao celular continua em `skills-na-run`.

### Fio do chat

A metade do chat pergunta ao processo a cada 700 ms enquanto a run está em curso, e o processo puxa as linhas novas da run nessa hora. O fio só é redesenhado quando muda, e o pensamento aberto continua aberto. As linhas leem o formato do SDK: `result.value` para diff e imagem, `createPlan` e `updateTodos` para o plano. A imagem é servida pela escuta local a partir do arquivo gerado. Construir envia o plano em modo Agente. Copiar usa a área de transferência do editor, e a citação relativa abre a partir da pasta escolhida.

### A revisão entra na hora

Cada falta vista na janela vira um cenário nesta spec e uma tarefa em `tasks.md`, e a issue espelha o arquivo. As três tarefas iniciais recebem o que a janela fez, sem segunda tarefa para o mesmo contrato. Sobra da janela e o que está fora ficam no relatório e não viram tarefa.

## Risks / Trade-offs

- A spec viva de `janela-do-editor` já pede a worktree do Cursor. Esta change não a reescreve: guarda o que a janela ainda não faz, para a implementação seguinte.
- O ícone do Open VSX depende da ficha publicada. Sem ícone na ficha, a janela não inventa um. O ícone genérico de hoje não substitui o da ficha.
- Percorrer a maquete pode acrescentar tarefas. As três iniciais permanecem e ganham a anotação do que a janela fez.
