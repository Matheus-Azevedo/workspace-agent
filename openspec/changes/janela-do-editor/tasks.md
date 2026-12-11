<!-- github-issue: Matheus-Azevedo/workspace-agent#15 -->

## 1. Contrato

- [x] 1.1 Tratar `docs/design/editor.html` como a lei dos painéis, da ordem, da cópia e das cores. A barra de título e a faixa de ícones são as do Code-OSS
- [x] 1.2 Manter o processo Python como runtime e o celular como cliente da mesma API
- [x] 1.3 Não implementar o chat em `GET /`. A change `conversa-na-janela` foi retirada

## 2. Casca

- [x] 2.1 Abrir o Code-OSS como a janela. O código do workbench é o clone em `Remote-Agent/code-oss`. A metade que troca usa o workbench: arquivos, terminal, git, problemas, recuo, codificação e linguagem. A extensão fica com o chat e as configurações que o workbench não tem. Sem o marketplace da Microsoft
- [x] 2.2 Subir o Code-OSS e o processo Python juntos. Fixar o chat numa metade e trocar a outra entre Arquivos, Worktree, Terminal, Logs, Extensões e Configurações. Fechar a janela grava o diretório desta cópia e encerra o processo
- [x] 2.3 Usar a activity bar do Dark+ como faixa, com 48 pixels, fundo `#333333`, Configurações no fim e a marca do ícone escolhido
- [x] 2.4 Pintar a abertura no Dark+ e a barra de status em `#007ACC`
- [x] 2.5 Aplicar Ctrl e +, Ctrl e - e Ctrl e 0 no tamanho da janela
- [x] 2.6 Fazer a barra de status abrir checkout, Problemas, ir para a linha, recuo, codificação, fim de linha e linguagem, como no Cursor e no VS Code
- [x] 2.7 Pôr «Pesquisar arquivos por nome» no centro da barra de título do código em `Remote-Agent/code-oss`. O nome `workspace-agent` e a pasta ficam juntos à esquerda. Ctrl e P pesquisa arquivos. Ctrl, Shift e P abre os comandos. Abrir a busca não muda a altura da barra nem empurra a janela. Minimizar, maximizar e fechar são os controles da janela. Minimizar deixa o processo no ar. Fechar grava o diretório e encerra o processo
- [x] 2.8 Gravar esta cópia em `$XDG_DATA_HOME/workspace-agent`, ou `~/.local/share/workspace-agent` se a variável não existir. Fora do repositório editado e fora de `~/.config/Cursor` e `~/.cursor`. Na raiz, o processo grava `accounts.json`, `folders.json`, `model.json`, `phone-secret.json`, `repositorios.json`, `mcp.json` com a conta em cada servidor, `skills.json` e `conversations.json`. Chave, segredo e token ficam em modo `0600` e não entram na conversa. O celular lê pela API. O Code-OSS usa `editor/` como `--user-data-dir`: layout, zoom, tema, ícones, extensões e editores abertos. O arquivo aberto volta pelo workbench, sem segunda cópia. Cada conta tem o perfil de navegador em `browser/<id>/`, modo `0700`, com o cookie de Entrar, Conectar, do site que a run abre e da página em cursor.com. Não usa o perfil do navegador do sistema nem o `editor/`. Relogar renova a sessão nesse perfil. Sair deixa o perfil no disco, no mesmo id. Apagar remove o perfil dessa conta
- [x] 2.9 Em Arquivos, recolher e devolver a listagem por um ícone na barra do editor, antes de Open Changes, no mesmo desenho dos outros ícones dessa barra. O chat continua na mesma largura
