## Context

O que foi construído primeiro é o processo Python: chave, pastas, run local com o SDK, comandos, modelo e a API que o celular já usa. A janela pequena só configura e mostra log. Fechar essa janela encerra o processo. O produto agora é um editor de código integrado com o app do celular. O processo continua o runtime. O celular continua cliente da mesma API. A base da janela é o Code-OSS, como extensão. O fork só entra se um patch do workbench for inevitável. O marketplace da Microsoft não entra.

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
- Construir o conector de browser, Postman e Jira. O `/` pode listar o comando. O perfil que guarda o login de cada conta fica em `janela-do-editor`. O conector em si não entra aqui.
- Subagentes, até o SDK local expôr o mesmo recurso.
- Transformar a Área de trabalho num instalador. Por enquanto ela continua o lançador desta cópia.
- Gravar um atalho de área de trabalho por conta. A troca na aba Conta substitui esse contorno. O lançador continua um só, desta cópia.
- Conectar Bitbucket, Azure ou outro hospedeiro. A pessoa pediu GitHub e GitLab.
- Usar o marketplace da Microsoft como galeria. A busca de extensões consulta o Open VSX.
- Listar sozinha as extensões já instaladas no Cursor ou no VS Code. Cada editor guarda a sua cópia.

## Decisions

### O desenho manda

`docs/design/editor.html` é a lei visual. Texto desta change só explica o comportamento. Se um implementador divergir do HTML, o HTML ganha. Ordem das abas, cópia, cores, o que cada clique abre e o arranjo de cada cartão são os do arquivo. Dados de Ana, `loja-api` e Farmácia digital são fictícios. A estrutura não é. O cartão do plano não é o selo do plano da conta: o nome e Construir ficam na mesma linha, e as tarefas ficam abaixo. A imagem gerada é uma prévia no fio, não um retângulo vazio. Os controles da janela ficam à direita da barra de título. O nome do programa e a pasta ficam juntos à esquerda, separados por um fio.

### Extensões

A metade mostra a busca «Buscar extensões no Open VSX», a seção Instaladas e a seção Recomendadas. Cada item tem marca, nome, uma linha e o estado Ativa ou o botão Instalar. Os nomes do desenho são fictícios.

O marketplace é de cada produto. O VS Code guarda as suas extensões em `~/.vscode/extensions`. O Cursor guarda as suas em `~/.cursor/extensions`. Instalar num não instala no outro, e esta IDE não lê essas pastas para montar a lista. O marketplace do VS Code é da Microsoft e o termo reserva o catálogo aos produtos oficiais. Esta base é Code-OSS, então essa galeria não entra. A busca da metade consulta o Open VSX (`https://open-vsx.org`), o registro aberto em que os autores da comunidade também publicam a extensão da API do editor.

A extensão feita por uma pessoa é o mesmo pacote nos dois editores quando ela publica pela API pública. Aqui ela entra de novo: pelo Open VSX, quando o autor também publicou lá, ou pelo `.vsix` que já está na pasta do Cursor ou do VS Code nesta máquina. Esse arquivo instala uma cópia nesta IDE, em `editor/extensions`, o diretório de dados do usuário do Code-OSS desta cópia (`--user-data-dir` em `editor/`, dentro de `$XDG_DATA_HOME/workspace-agent` ou `~/.local/share/workspace-agent`). A IDE não chama a galeria da Microsoft para buscá-lo e não escreve nas pastas do Cursor nem do VS Code. Extensão que usa API só do Cursor ou só do VS Code da Microsoft não roda.

Plugin de MCP, regra e skill é outro catálogo, o da aba MCP e plugins. A origem «marketplace» dessa aba é o catálogo de plugins, não a galeria de extensão de editor. Skill continua na aba Skills. Nenhuma das duas listas substitui a busca do Open VSX.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
- O Open VSX não tem toda extensão que só existe na galeria da Microsoft. O caminho dessa extensão é o `.vsix` que o Cursor ou o VS Code já guardou nesta máquina.
