## Context

O que foi construído primeiro é o processo Python: chave, pastas, run local com o SDK, comandos, modelo e a API que o celular já usa. A janela pequena só configura e mostra log. Fechar essa janela encerra o processo. O produto agora é um editor de código integrado com o app do celular. O processo continua o runtime. O celular continua cliente da mesma API. A base da janela é o Code-OSS, como extensão. O fork só entra se um patch do workbench for inevitável. O marketplace da Microsoft não entra.

`docs/design/editor.html` é a lei visual. O texto que estava na change `ide` e na issue 14 foi repartido nestas quatro changes, na ordem de implementação: `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor`, `extensoes-do-editor`. Nenhum requisito nem decisão foi cortado. A cópia integral continua em `openspec/changes/archive/2026-12-09-ide/`. Esta change cobre o pedaço abaixo. As outras três continuam valendo para o que é delas. Skills na run e a pergunta no celular continuam em `skills-na-run`. A retomada depois de o processo cair continua em `retomar-conversa`.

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
- Skills na run e retomada depois de encerrar o processo. Continuam em `skills-na-run` e `retomar-conversa`.
- Conectores de browser, Postman e Jira. O `/` pode listar o comando. O conector não entra aqui.
- Subagentes, até o SDK local expôr o mesmo recurso.
- Transformar a Área de trabalho num instalador. Por enquanto ela continua o lançador desta cópia.
- Gravar um atalho de área de trabalho por conta. A troca na aba Conta substitui esse contorno. O lançador continua um só, desta cópia.
- Conectar Bitbucket, Azure ou outro hospedeiro. A pessoa pediu GitHub e GitLab.
- Usar o marketplace da Microsoft como galeria. A busca de extensões consulta o Open VSX.
- Listar sozinha as extensões já instaladas no Cursor ou no VS Code. Cada editor guarda a sua cópia.

## Decisions

### O desenho manda

`docs/design/editor.html` é a lei visual. Texto desta change só explica o comportamento. Se um implementador divergir do HTML, o HTML ganha. Ordem das abas, cópia, cores, o que cada clique abre e o arranjo de cada cartão são os do arquivo. Dados de Ana, `loja-api` e Farmácia digital são fictícios. A estrutura não é. O cartão do plano não é o selo do plano da conta: o nome e Construir ficam na mesma linha, e as tarefas ficam abaixo. A imagem gerada é uma prévia no fio, não um retângulo vazio. Os controles da janela ficam à direita da barra de título. O nome do programa e a pasta ficam juntos à esquerda, separados por um fio.

### Uma metade fica, a outra troca

O programa abre como o editor. O chat ocupa uma metade e não sai. A outra metade mostra exatamente um destes: Arquivos, Worktree, Terminal, Logs, Extensões, Configurações. Abrir outro substitui o que estava. O anterior sai. Não há colunas extras.

### Barra de ícones

A faixa tem 48 pixels, fundo `#333333`. Só ícones, de cima para baixo: Arquivos, Worktree, Terminal, Logs, Extensões. Configurações fica no fim, separada. O ícone escolhido fica branco, com a marca branca na borda esquerda. Os outros ficam em branco a 50%. O nome continua no rótulo acessível.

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

À esquerda da barra de título, `workspace-agent` e o nome da pasta ficam juntos, separados por um fio. No centro fica a busca do Cursor. À direita ficam minimizar, maximizar e fechar. Minimizar esconde o corpo e a barra de status. Maximizar ocupa a página e o botão passa a restaurar. Fechar esconde a janela e deixa conversas, pasta e arquivo. Abrir de novo traz a janela. A busca é um campo de 22 pixels, raio 6, fundo branco a 5% e borda branca a 20%, com a lupa e o texto «Pesquisar arquivos por nome». O clique e Ctrl e P abrem a pesquisa dos arquivos da pasta escolhida. Ctrl, Shift e P abre os comandos: Arquivos, Worktree, Terminal, Logs, Extensões, Configurações, Problemas e Ir para a linha. A lista desce desse mesmo campo e cobre o que está abaixo. O lugar do campo fica reservado com 22 pixels. Esconder o botão de repouso não encolhe a barra nem empurra o corpo, a faixa, as metades, o chat nem a barra de status. As cores são as do Dark+ em uso nesta máquina, não as do tema Cursor Dark.

### Zoom

Ctrl e + aumentam. Ctrl e - diminuem. Cada passo é 0,1, entre 0,5 e 2. Ctrl e 0 volta a 1. O atalho vale para a janela inteira.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
- O Open VSX não tem toda extensão que só existe na galeria da Microsoft. O caminho dessa extensão é o `.vsix` que o Cursor ou o VS Code já guardou nesta máquina.
