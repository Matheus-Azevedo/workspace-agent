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

### A revisão entra na hora

Cada falta vista na janela vira um cenário nesta spec e uma tarefa em `tasks.md`, e a issue espelha o arquivo. As três tarefas iniciais recebem o que a janela fez, sem segunda tarefa para o mesmo contrato. Sobra da janela e o que está fora ficam no relatório e não viram tarefa.

## Risks / Trade-offs

- A spec viva de `janela-do-editor` já pede a worktree do Cursor. Esta change não a reescreve: guarda o que a janela ainda não faz, para a implementação seguinte.
- O ícone do Open VSX depende da ficha publicada. Sem ícone na ficha, a janela não inventa um. O ícone genérico de hoje não substitui o da ficha.
- Percorrer a maquete pode acrescentar tarefas. As três iniciais permanecem e ganham a anotação do que a janela fez.
