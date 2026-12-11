## Context

O que foi construído primeiro é o processo Python: chave, pastas, run local com o SDK, comandos, modelo e a API que o celular já usa. A janela pequena só configura e mostra log. Fechar essa janela encerra o processo. O produto agora é um editor de código integrado com o app do celular. O processo continua o runtime. O celular continua cliente da mesma API. A base da janela é o código do workbench em `Remote-Agent/code-oss`. O marketplace da Microsoft não entra.

`docs/design/editor.html` é a lei visual. O texto que estava na change `ide` e na issue 14 foi repartido nestas quatro changes, na ordem de implementação: `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor`, `extensoes-do-editor`. Nenhum requisito nem decisão foi cortado. A cópia integral continua em `openspec/changes/archive/2026-12-09-ide/`. Esta change cobre o pedaço abaixo. As outras três continuam valendo para o que é delas. Skills na run e a pergunta no celular continuam em `skills-na-run`. Continuar depois que o processo sobe de novo usa o mesmo agente já salvo e faz parte de `chat-do-editor`.

## Goals / Non-Goals

**Goals:**

- Reproduzir `docs/design/editor.html` sem reinterpretar layout, ordem, cores ou cópia.
- Manter o processo como runtime e o celular como cliente.
- Persistir o que o Cursor persiste ao fechar a janela.
- Fazer as conversas nascidas neste processo serem as que o celular lista, continua e para.

**Non-Goals:**

- Implementar nesta change.
- Construir o chat em `GET /`. Isso era a change `conversa-na-janela`.
- Importar o chat aberto no editor do Cursor. RNF-003 continua.
- Skills na run e a pergunta no celular. Continuam em `skills-na-run`.
- Construir o conector de browser, Postman e Jira. O `/` pode listar o comando. O perfil que guarda o login de cada conta entra nesta change. O conector em si não.
- Subagentes, até o SDK local expôr o mesmo recurso.
- Transformar a Área de trabalho num instalador. Por enquanto ela continua o lançador desta cópia.
- Gravar um atalho de área de trabalho por conta. A troca na aba Conta substitui esse contorno. O lançador continua um só, desta cópia.
- Conectar Bitbucket, Azure ou outro hospedeiro. A pessoa pediu GitHub e GitLab.
- Usar o marketplace da Microsoft como galeria. A busca de extensões consulta o Open VSX.
- Listar sozinha as extensões já instaladas no Cursor ou no VS Code. Cada editor guarda a sua cópia.

## Decisions

### O desenho manda

`docs/design/editor.html` é a lei dos painéis, da ordem, da cópia e das cores. Onde o controle da janela do sistema contradiz a maquete, vale a janela do Code-OSS. Dados de Ana, `loja-api` e Farmácia digital são fictícios. A estrutura não é. O cartão do plano não é o selo do plano da conta: o nome e Construir ficam na mesma linha, e as tarefas ficam abaixo. A imagem gerada é uma prévia no fio, não um retângulo vazio. Os controles da janela são os do Code-OSS, à direita da barra de título. O nome do programa e a pasta ficam juntos à esquerda, separados por um fio.

### Uma metade fica, a outra troca

O programa abre como o editor. O Code-OSS é a janela e sobe junto com o processo Python. Fechar essa janela grava o diretório desta cópia e encerra o processo. A janela pequena do navegador deixa de ser a superfície.

### Onde os dados ficam

Um diretório só, nesta máquina, fora do repositório que a pessoa está editando e fora do Cursor. O caminho é `$XDG_DATA_HOME/workspace-agent` quando a variável existe, e `~/.local/share/workspace-agent` quando não existe. Não é `~/.config/Cursor`, não é `~/.cursor` e não é o `state.vscdb` do Cursor. O chat já aberto no Cursor continua nesse banco.

O processo Python é o dono da raiz. O celular nunca abre esses arquivos: pede pela API.

| Arquivo              | O que guarda                                                                                                                    | Modo                     |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------ |
| `accounts.json`      | Cada conta do Cursor, a chave de cada uma e qual está em uso                                                                    | `0600`                   |
| `folders.json`       | Pastas cadastradas e a pasta escolhida                                                                                          | o da umask               |
| `model.json`         | Modelo escolhido                                                                                                                | o da umask               |
| `phone-secret.json`  | Segredo do celular                                                                                                              | `0600`                   |
| `repositorios.json`  | Token de GitHub e token de GitLab de cada conta                                                                                 | `0600`                   |
| `mcp.json`           | Servidores que a run chama, a conta que entrou em cada um, alcance, estado e segredo. A run chama só os ligados da conta em uso | `0600` se houver segredo |
| `skills.json`        | Quais skills estão ligadas, sem o texto da skill                                                                                | o da umask               |
| `conversations.json` | Cada conversa: id do agente, pasta, conta e o fio, inclusive aba fechada. Sem chave, segredo ou token                           | o da umask               |
| `browser/<id>/`      | Cookie e login do navegador dessa conta: Entrar, Conectar, site que a run abre e a página em cursor.com                         | `0700`                   |

O Code-OSS desta cópia sobe com `--user-data-dir` em `editor/`, dentro desse mesmo diretório. Aí ficam layout, zoom, tema, ícones, extensões instaladas e os editores abertos. O arquivo aberto volta por esse workbench. O processo não guarda uma segunda cópia dele. Tema e zoom não vão para os JSON da raiz: a aba Temas escreve no `editor/`.

O que fica logado no navegador não entra em `editor/` nem no perfil do Chrome ou do Edge do sistema. Cada conta tem `browser/<id>/`, e o id é o da conta em `accounts.json`. Entrar num MCP, conectar GitHub ou GitLab, abrir um site na run e abrir a conta em cursor.com usam o perfil da conta em uso. Trocar de conta troca o perfil. O outro continua no disco. Relogar renova a sessão nesse perfil e não apaga cookie, conversa, servidor nem token. Sair tira a conta da lista e deixa o perfil no disco, no mesmo id. Apagar é o que remove o perfil e os dados dessa conta.

Fechar grava os JSON do processo, deixa o `editor/` como o Code-OSS o grava e encerra o processo. Abrir de novo lê esses arquivos. A memória só do processo não cumpre este contrato.

O chat ocupa uma metade, na mesma largura da outra, e não sai: não se esconde e não cobre a outra metade. A outra metade mostra exatamente um destes: Arquivos, Worktree, Terminal, Logs, Extensões, Configurações. Em Arquivos, a listagem recolhe e volta por um ícone na barra do editor, antes de Open Changes, no mesmo desenho dos outros ícones dessa barra. Abrir outro substitui o que estava. O anterior sai. Não há colunas extras. Arquivos, terminal, git, problemas, recuo, codificação, fim de linha e linguagem são os do workbench. A extensão não reimplementa o editor de texto. Ela fica com o chat e com as configurações que o workbench não tem. O código desse workbench é o clone de `microsoft/vscode` em `Remote-Agent/code-oss`. A barra de título desse código tem o nome e a pasta à esquerda e a busca no centro.

### Barra de ícones

A faixa é a activity bar do Dark+. Ela tem 48 pixels e fundo `#333333`. As vistas são, de cima para baixo: Arquivos, Worktree, Terminal, Logs, Extensões. Configurações fica no fim. O ícone escolhido fica branco, com a marca do item ativo. Os outros ficam em branco a 50%. O nome continua no rótulo acessível.

### Cores de abertura

O tema em uso ao abrir é o Dark+, o tema ativo neste Cursor.

| Parte                             | Cor                                |
| --------------------------------- | ---------------------------------- |
| Editor e chat                     | `#1E1E1E`                          |
| Barra de título                   | `#3C3C3C`                          |
| Árvore, cartões, compositor       | `#252526`                          |
| Texto                             | `#CCCCCC`, código `#D4D4D4`        |
| Seleção de arquivo e item de menu | `#04395E`                          |
| Barra de status                   | `#007ACC`, texto branco, 22 pixels |
| Palavra-chave                     | `#569CD6`                          |
| Nome de função                    | `#DCDCAA`                          |
| Borda de controle                 | `#454545`                          |

A barra de status faz o que a do Cursor e a do VS Code fazem. Cada item abre a mesma ação.

| Item             | Ação                                                                                                    |
| ---------------- | ------------------------------------------------------------------------------------------------------- |
| Ramo, à esquerda | Checkout da pasta escolhida. O ramo marcado é o atual.                                                  |
| Erros e avisos   | Problemas, na metade ao lado do chat. Sem erro, a frase é «Nenhum problema foi detectado no workspace.» |
| Ln, Col          | Ir para a linha. A pessoa digita a linha e, se quiser, a coluna.                                        |
| Recuo            | Alterar recuo: espaços, tabulação, tamanho, converter e detectar.                                       |
| Codificação      | Reabrir com codificação ou salvar com codificação, e a lista de códigos.                                |
| LF ou CRLF       | Selecionar o fim de linha.                                                                              |
| Linguagem        | Selecionar o modo de linguagem, com busca.                                                              |

A lista abre no centro da barra de título, no mesmo lugar do seletor do Cursor. Ali também ficam Ctrl e P e Ctrl, Shift e P. Problemas não tem painel inferior: esta IDE mostra esse painel na metade que troca.

### Barra de comandos

À esquerda da barra de título, `workspace-agent` e o nome da pasta ficam juntos, separados por um fio. No centro fica o command center. À direita ficam minimizar, maximizar e fechar, os controles da janela do Code-OSS. Minimizar esconde a janela inteira e deixa o processo no ar. Maximizar ocupa a tela e o controle passa a restaurar. Fechar grava o diretório desta cópia e encerra o processo. Abrir de novo traz a janela com a pasta que estava aberta. Ctrl e P pesquisam os arquivos da pasta escolhida. Ctrl, Shift e P abre os comandos: Arquivos, Worktree, Terminal, Logs, Extensões, Configurações, Problemas e Ir para a linha. Abrir a busca não muda a altura da barra nem empurra o corpo. As cores são as do Dark+ em uso nesta máquina, não as do tema Cursor Dark.

### Zoom

Ctrl e + aumentam. Ctrl e - diminuem. Cada passo é 0,1, entre 0,5 e 2. Ctrl e 0 volta a 1. O atalho vale para a janela inteira.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
- O código do workbench está em `Remote-Agent/code-oss`. A barra de título desse código segue o desenho. O comando `code-oss` sobe o build desse código, do ramo `workspace-agent` de `Matheus-Azevedo/vscode`.
- O Open VSX não tem toda extensão que só existe na galeria da Microsoft. O caminho dessa extensão é o `.vsix` que o Cursor ou o VS Code já guardou nesta máquina.
