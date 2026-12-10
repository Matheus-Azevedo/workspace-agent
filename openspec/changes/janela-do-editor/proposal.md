## Why

O que existe hoje é o processo Python e a janela pequena de configuração. O produto passa a ser um editor de código integrado com o app do celular. Esta change abre essa janela. O processo continua o runtime. O celular continua cliente da mesma API. O desenho `docs/design/editor.html` é a lei visual. O texto veio da change `ide` e da issue 14, sem corte. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`.

## What Changes

- A superfície do produto passa a ser o editor. O chat ocupa uma metade e fica. A outra metade mostra uma coisa só por vez: Arquivos, Worktree, Terminal, Logs, Extensões ou Configurações.
- O menu lateral é só de ícones, na ordem do desenho, com Configurações no fim.
- As cores de abertura são as do Dark+. A barra azul faz checkout, problemas, ir para a linha, recuo, codificação, fim de linha e linguagem. Problemas abre na metade ao lado do chat.
- A busca fica no centro da barra de título. O nome do programa e a pasta ficam juntos à esquerda. Minimizar, maximizar e fechar ficam à direita. Ctrl e P pesquisa arquivos. Ctrl, Shift e P abre os comandos. Abrir a busca não muda a altura da barra.
- Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela.
- A janela é o Code-OSS, subida junto com o processo Python. A metade que troca é o workbench: arquivos, terminal, git, problemas, recuo, codificação e linguagem. A extensão fica com o chat e as configurações que o workbench não tem. O fork só entra se a barra de título ou a faixa de ícones não couberem. Sem o marketplace da Microsoft. A galeria fica em `extensoes-do-editor`. Fechar a janela guarda o estado e encerra o processo.
- A change `conversa-na-janela` não se implementa. O chat não entra em `GET /`.

## Capabilities

### New Capabilities

- `janela-do-editor`: a casca do editor, a barra de título, a barra de status, as duas metades e o zoom, como em `docs/design/editor.html`.

### Modified Capabilities

## Impact

- Entra a extensão sobre o Code-OSS. O processo Python continua o runtime. O celular continua cliente desse processo.
- Configurações, o chat completo e a galeria vêm nas changes seguintes, nesta ordem: `configuracoes-do-editor`, `chat-do-editor`, `extensoes-do-editor`.
- Não se implementa código até que seja pedido.
