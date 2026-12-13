## Why

A janela aberta ainda não cumpre três contratos que o desenho e o caderno já fecharam: a Worktree da faixa, a largura da listagem de Arquivos e o ícone de cada extensão. Esta change guarda a revisão da janela contra `docs/design/editor.html`. O que falta entra aqui, no momento em que a janela mostra a diferença. A implementação segue `tasks.md`.

## What Changes

- A Worktree da faixa passa a ser a worktree do Cursor, na pasta escolhida. Um checkout git isolado, com a pasta principal intocada até a pessoa trazer o resultado. No chat do editor, `/worktree` continua a conversa nesse checkout, `/apply-worktree` traz as alterações para a pasta principal, `/delete-worktree` remove o checkout e `/best-of-n` dá um checkout a cada modelo. A preparação lê `.cursor/worktrees.json`. As duas linhas do desenho são fictícias.
- A aba lateral de Arquivos guarda a largura que a pessoa escolheu. Trocar de painel e voltar, recolher e abrir, e fechar e reabrir a janela não devolvem essa aba à largura inicial.
- Cada extensão em Instaladas, Recomendadas e na busca mostra o ícone da ficha no Open VSX, o mesmo da galeria. O ícone genérico que a janela mostra hoje não cumpre isso.
- Repositórios passa a ligar várias contas do GitHub e do GitLab na mesma conta do Cursor, com o usuário de cada uma, Desconectar próprio e a lista de repositórios de cada conexão.
- MCP e plugins passa a funcionar como no Cursor: pesquisar, remover, adicionar servidor com comando ou endereço, estado e ferramentas lidos do servidor, login do servidor, plugin do marketplace, de um repositório ou desta máquina. A run passa a chamar os servidores ligados da conta em uso.
- A run do chat passa a receber as skills ligadas, inclusive as da pasta da pessoa.
- O fio do chat passa a mostrar o que o Cursor mostra: markdown completo, imagem, pergunta que segura a run, plano com estado, pensamento, ferramentas com verbo e diff, e o texto chegando com a run em curso.
- A aba Área de trabalho troca o botão de atalho por **Instalar**, com um texto que diz o que ele faz. O botão abre um modal: primeiro pergunta, com a lista de passos e os que pedem a senha de administrador; Não fecha sem efeito; Sim corre os passos em falta no próprio modal, com o progresso de cada um e o resultado. O caminho é um script único, `scripts/instalar`, que a pessoa corre no terminal na primeira vez e que o botão volta a usar para verificar e reparar. O atalho criado passa a abrir a janela sem `node` no `PATH` e sem o wrapper `~/.local/bin/code-oss`: o runtime lança o Electron já compilado do `../code-oss`, e `scripts/abrir-janela` grava um log e avisa quando a janela não abre.
- A página HTML antiga da escuta local (`Listener`) sai: as rotas `/retirar`, `/logs`, `/chave`, `/celular`, `/tunel`, `/pastas`, `/atalho`, `/pulso`, `/base.css` e as funções que só a desenhavam. Ficam `/editor/*`, `/mcp/retorno` e `/aplicativo/fechar`. A API do celular (`HomeListener`) não muda.
- A aba App ganha as duas funções que só existiam na página antiga: **Desligar túnel**, com o túnel ligado, e **Instalar cloudflared**, com confirmação, quando a verificação não acha o binário.

## Capabilities

### New Capabilities

- `revisao-e-melhorias`: a worktree do Cursor na faixa, a largura guardada da listagem de Arquivos, o ícone da extensão no Open VSX, as várias contas de repositório, MCP e plugins como no Cursor, as skills na run do chat e o fio do chat como o Cursor.

### Modified Capabilities

## Impact

- A janela já aberta é a superfície. `docs/design/editor.html` permanece a lei visual e não muda.
- A worktree do Cursor, a largura da listagem e o ícone da extensão ficam nesta change. `skills-na-run` continua a escuta da pergunta no celular. `comandos-do-editor` continua a lista de comandos.
- As skills ligadas entram na run por esta change. A pergunta que segura a run nasce aqui; entregar essa mesma pergunta ao celular continua em `skills-na-run`.
- A implementação segue `tasks.md`.
- A tarefa 15 toca `scripts/`, `shortcut.py`, `window.py`, `__main__.py`, `editor_settings.py`, `http.py` (só a `Listener`), `configuracoes.html`, o README e os docs que citavam a página antiga. O segredo, o túnel, `phone.py`, `tunnel.py` e a `HomeListener` continuam como estão.

## Non-goals

- Não alterar `docs/design/editor.html`.
- Não tratar as duas linhas do desenho como o painel Worktree.
- Não trazer a Agents Window do Cursor.
- Não copiar `skills-na-run` nem `comandos-do-editor` para esta change.
- Não arquivar, não fazer push e não fechar a issue nesta passagem.
- Não recompilar o editor por baixo da janela aberta: pelo botão, dependências, compilação e Electron só são verificados.
- Não alterar a `HomeListener`, `phone.py` nem `tunnel.py`. Não mexer no app do celular (`../cloud-agent`).
