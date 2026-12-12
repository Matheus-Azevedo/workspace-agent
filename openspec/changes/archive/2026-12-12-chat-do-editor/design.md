## Context

O que foi construído primeiro é o processo Python: chave, pastas, run local com o SDK, comandos, modelo e a API que o celular já usa. A janela pequena só configura e mostra log. Fechar essa janela encerra o processo. O produto agora é um editor de código integrado com o app do celular. O processo continua o runtime. O celular continua cliente da mesma API. A base da janela é o Code-OSS, como extensão. O fork só entra se um patch do workbench for inevitável. O marketplace da Microsoft não entra.

`docs/design/editor.html` é a lei visual. O texto que estava na change `ide` e na issue 14 foi repartido nestas quatro changes, na ordem de implementação: `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor`, `extensoes-do-editor`. Antes deste chat entra `aplicativo-unico`: a janela e o runtime já saem no mesmo aplicativo, e o desenho permanece. Nenhum requisito nem decisão foi cortado. A cópia integral continua em `openspec/changes/archive/2026-12-09-ide/`. Esta change cobre o pedaço abaixo. As outras três continuam valendo para o que é delas. Skills na run e a pergunta no celular continuam em `skills-na-run`. Continuar depois que o processo sobe de novo usa o mesmo agente já salvo e faz parte de `chat-do-editor`.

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

### Chat

Abas, uma conversa visível. No fim da faixa, o `+` fica na frente do ícone de histórico. O `+` abre outra. `×` fecha só aquela aba. O fio mostra os mesmos tipos de mensagem do chat do Cursor, não texto puro. O pedido fica num bloco `#2D2D2D` e pode ter código curto. O pensamento fica recolhido em «Pensou» e abre ao clique. A resposta em markdown tem ênfase, lista, código em linha, bloco com a linguagem e Copiar, tabela e citação `arquivo:linha`. A citação abre o arquivo. A ferramenta é uma linha com `›`: leu, buscou, editou com a conta `+` e `−`, executou comando, chamou MCP e falhou. A imagem gerada aparece no fio. O plano é um cartão com o nome do plano, a conta das tarefas, os passos feitos e o passo em andamento, e o botão Construir na mesma linha do nome. A pergunta tem alternativas, Outro, Pular e Continuar. Continuar grava a alternativa escolhida. O fio rola dentro da metade. O compositor é um cartão com o placeholder «Pedir uma continuação», os botões Agente e o modelo, e o envio circular claro. Com a run parada, enviar continua o mesmo agente. Com a run em curso, enviar chama `steer` dessa run, como no Cursor com a fila em `steer`: a mensagem entra na run atual, a resposta cede e outro agente não abre. A recusa «já existe uma run» não vale para esse envio. Se a conta recusar o `steer`, a tela diz que a mensagem não entrou. Cada conta tem o seu cliente do SDK. Trocar de conta ou de pasta não reutiliza o cliente da primeira run. O fio recebe os eventos enquanto a run corre. Não espera o fim para mostrar o texto. Pensamento, plano, pergunta e a conta de linhas vêm desses eventos. O botão de enviar vira Parar, um quadrado, enquanto a run trabalha. Parar cancela.

Enquanto processa, o fio copia o Cursor. O cabeçalho é Trabalhando, com o giro. Embaixo, os passos: o concluído fica no passado, «Leu src/health.ts», e o atual fica no gerúndio, «Lendo src/health.ts», com o giro. O texto da resposta aparece à medida que chega. A mensagem enviada no meio leva a marca Direcionamento e o bloco Trabalhando continua abaixo dela. Ao terminar, o cabeçalho recolhe em Pensou.

Histórico abre a lista das conversas salvas, inclusive a aba que já foi fechada. Escolher uma abre a aba de novo com o fio intacto.

Agente abre o menu de modos, para cima: Agente (edita arquivos e executa comandos), Plan, Debug e Ask. O nome escolhido fica no botão.

O modelo abre o seletor do Cursor: busca «Buscar modelos...», Auto como padrão da conta, o modelo marcado e os parâmetros dele. No desenho o marcado é Grok 4.7, com Contexto 256K, Esforço Medium e Fast ligado, e os outros modelos desta conta: Composer 2.5, Sonnet 4.5, Opus 4.5 e Grok 4.6. A lista real vem da conta. O arranjo é o do desenho.

A barra da direita do fio copia a do Cursor no Dark+, não a barra do sistema. Tem 10px, o trilho é transparente e o polegar é uma cápsula. A cor parada é `#79797966`. Com o ponteiro em cima fica `#646464b3`. Ao arrastar fica `#bfbfbf66`. O aviso «Trocou para o Composer. O limite dos outros modelos acabou.» fica acima do compositor e na mesma largura dele: os dois recuam 14px de cada lado da metade. Não ocupa a largura inteira do chat.

Quando o período da conta esgota os outros modelos, o chat faz o que o Cursor faz no estágio de troca automática. O modelo marcado deixa de ser o nomeado e passa a ser o Composer, o modelo básico da conta. O aviso fica acima do compositor: «Trocou para o Composer. O limite dos outros modelos acabou.» O texto «Mais uso» abre `https://cursor.com/dashboard?tab=spending`. Dispensar esconde o aviso e o Composer continua. Escolher de novo um modelo nomeado, com o limite ainda esgotado, troca outra vez para o Composer. Auto e Composer não disparam essa troca. Se os dois bolsos incluídos esgotam, o aviso é de que não há consumo e a run nomeada não começa. O número vem da mesma leitura da conta, não de uma conta local. No desenho a conta Pessoal está com os outros modelos em 100%, então a janela já abre no Composer com o aviso.

### Persistência

Cada conversa nasce com a pasta escolhida e a conta em uso. Trocar a pasta troca as abas abertas e o histórico pelos dessa pasta. Trocar a conta troca as abas e o histórico pelos dessa conta, dentro da pasta aberta. A outra conta continua ligada. Nada é apagado e nenhum fio muda de dono: a conversa da pasta e da conta anteriores volta quando as duas são escolhidas de novo. Um chat novo nasce na pasta escolhida agora e na conta em uso agora. O celular lista esse fio em Diretório local, e a run usa a chave dessa conta. Sair de uma conta tira ela da lista e deixa os fios, os servidores MCP e o perfil de navegador no disco, no mesmo id. Relogar renova a sessão e não apaga isso. Apagar remove os dessa conta. Os da outra conta continuam.

Fechar a janela não apaga. As conversas, abertas ou só no histórico, ficam em `conversations.json`, na raiz do diretório desta cópia: `$XDG_DATA_HOME/workspace-agent`, ou `~/.local/share/workspace-agent`. Cada registro traz o id do agente, a pasta, a conta e o fio. Não traz a chave, o segredo nem o token. O arquivo aberto não é copiado para esse JSON: volta pelo workbench, em `editor/`. Essas conversas, nascidas neste processo, são as que o celular lista, continua e para em Diretório local. O celular as recebe pela API e não abre o arquivo. O chat já aberto no editor do Cursor não entra nessa lista e continua no banco do Cursor. O processo que morre ao fechar a janela pequena de hoje não é o modelo desta IDE. A memória só do processo, como está hoje, não cumpre este contrato. Quando o processo encerra e sobe de novo, a continuação lê esse arquivo e usa o mesmo agente já salvo: o processo chama `AsyncAgent.resume` com o id gravado, a pasta dessa conversa e a chave dessa conta, lida de `accounts.json`. Não abre um agente novo nem cola o texto antigo. Se o SDK não achar o agente, a continuação responde 404. Não há uma segunda lista só com identificador e nome da pasta, escondida do editor. A change `retomar-conversa` guardava essa segunda lista e foi retirada.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
- O Open VSX não tem toda extensão que só existe na galeria da Microsoft. O caminho dessa extensão é o `.vsix` que o Cursor ou o VS Code já guardou nesta máquina.
