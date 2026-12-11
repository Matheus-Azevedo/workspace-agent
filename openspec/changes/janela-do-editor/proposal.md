## Why

O que existe hoje é o processo Python e a janela pequena de configuração. O produto passa a ser um editor de código integrado com o app do celular. Esta change abre essa janela. O processo continua o runtime. O celular continua cliente da mesma API. O desenho `docs/design/editor.html` é a lei visual. O texto veio da change `ide` e da issue 14, sem corte. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`.

## What Changes

- A superfície do produto passa a ser o editor. O chat ocupa uma metade, na mesma largura da outra, e fica. A outra metade mostra uma coisa só por vez: Arquivos, Worktree, Terminal, Logs, Extensões ou Configurações. Em Arquivos, a listagem recolhe e volta por um ícone na barra do editor, antes de Open Changes.
- O menu lateral é a activity bar do Dark+. As vistas seguem a ordem do desenho, com Configurações no fim. O fundo é `#333333` e o ícone escolhido fica marcado.
- As cores de abertura são as do Dark+. A barra azul faz checkout, problemas, ir para a linha, recuo, codificação, fim de linha e linguagem. Problemas abre na metade ao lado do chat.
- A busca no centro da barra de título é o command center. O nome do programa e a pasta ficam juntos à esquerda. Minimizar, maximizar e fechar são os controles da janela do Code-OSS. Minimizar deixa o processo no ar. Fechar grava o diretório e encerra o processo. Ctrl e P pesquisa arquivos. Ctrl, Shift e P abre os comandos. Abrir a busca não muda a altura da barra.
- Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela.
- A janela é o Code-OSS, subida junto com o processo Python. O código do workbench é o clone de `microsoft/vscode` em `Remote-Agent/code-oss`. A barra de título desse código mostra `workspace-agent` e a pasta à esquerda, e «Pesquisar arquivos por nome» no centro. A metade que troca é o workbench: arquivos, terminal, git, problemas, recuo, codificação e linguagem. A extensão fica com o chat e as configurações que o workbench não tem. Sem o marketplace da Microsoft. A galeria fica em `extensoes-do-editor`. Fechar a janela grava o diretório desta cópia e encerra o processo. O comando `code-oss` sobe o build desse código, do ramo `workspace-agent` de `Matheus-Azevedo/vscode`.
- Os dados desta cópia ficam num diretório só, nesta máquina: `$XDG_DATA_HOME/workspace-agent`, ou `~/.local/share/workspace-agent`. Fora do repositório editado, fora de `~/.config/Cursor` e fora de `~/.cursor`. O processo é dono dos arquivos da raiz: contas e chaves, pastas, modelo, segredo do celular, tokens de GitHub e GitLab, MCP com a conta que entrou em cada servidor, o interruptor das skills e as conversas. Chave, segredo e token ficam em modo `0600`. O celular lê pela API e não abre o arquivo. O Code-OSS usa o subdiretório `editor/` como dados do usuário: layout, zoom, tema, ícones, extensões e editores abertos. O arquivo aberto volta pelo workbench. Cada conta tem o perfil de navegador em `browser/<id>/`: cookie e login de Entrar, de Conectar, do site que a run abre e da página da conta em cursor.com. Esse perfil não é o do navegador do sistema e não fica dentro de `editor/`. Relogar renova a sessão nesse perfil. Sair deixa o perfil no disco. Apagar remove o perfil dessa conta. O chat já aberto no Cursor continua no banco do Cursor.
- A change `conversa-na-janela` não se implementa. O chat não entra em `GET /`.

## Capabilities

### New Capabilities

- `janela-do-editor`: a casca do editor, a barra de título e a faixa do Code-OSS, a barra de status, as duas metades e o zoom, como em `docs/design/editor.html`, com os controles da janela do sistema.

### Modified Capabilities

## Impact

- Entra a extensão sobre o Code-OSS. O processo Python continua o runtime. O celular continua cliente desse processo.
- Configurações, o chat completo e a galeria vêm nas changes seguintes, nesta ordem: `configuracoes-do-editor`, `chat-do-editor`, `extensoes-do-editor`.
- Não se implementa código até que seja pedido.
