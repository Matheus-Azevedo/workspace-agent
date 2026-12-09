## Context

O processo já guarda a chave nesta máquina, cadastra pastas, abre run local com o SDK e atende o celular. A janela pequena só configura e mostra log. A pessoa quer a ferramenta evoluindo para a IDE que ela desenhou, com o mesmo arranjo do Cursor que ela usa, pintada com o Dark+ desta máquina.

A base é o Code-OSS. O agente, a conta, os modelos e os comandos vêm do SDK e do processo já feitos. A interface é uma extensão. O fork do Code-OSS só entra se um patch do workbench for inevitável. O marketplace proprietário da Microsoft não entra.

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

### Pastas

O produto só cadastra pastas. O cadastro fica em Configurações, aba Pastas: nome, caminho, Retirar e Escolher pasta. Não se navega o disco inteiro em Arquivos.

Escolher uma pasta nessa lista é a pasta aberta. Arquivos mostra só os arquivos dela. Worktree mostra só as árvores dela. A barra de título mostra o nome dessa pasta ao lado de `workspace-agent`. No desenho, `loja-api` começa escolhida, com `health.ts` e `app.ts`. Farmácia digital troca para `estoque.ts`, `pedido.ts` e as árvores `Farmácia digital` e `farmacia-estoque`.

### Configurações

Menu horizontal no topo da metade: Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App, Área de trabalho. Uma aba por vez.

Conta guarda mais de uma conta do Cursor ao mesmo tempo. Os atalhos da área de trabalho eram o contorno: a maioria abria a conta pessoal e um abria a conta do trabalho. Aqui o clique numa conta troca a conta em uso e não sai da outra. A conta em uso é a que o processo usa numa run local nova. Cada linha tem Detalhes. Detalhes abre a página daquela conta e não troca a conta por si. A volta é o texto «Contas» com a seta, no topo, sem fundo e sem borda. Não é o botão cinza de Trocar nem de Apagar. A página tem inicial, nome, e-mail, plano, uso incluído, renovação, Abrir painel e Sair, e a chave dessa conta. Sair tira só essa conta. Se ela era a em uso, a seguinte passa a estar em uso. A chave não aparece. Trocar e Apagar ficam nessa página. Adicionar conta inclui outra sem sair das que já estão e passa a usá-la. No desenho, Pessoal começa em uso e Empresa está ligada ao lado. Os nomes são fictícios. Não se usa o nome de um empregador.

Repositórios conecta GitHub e GitLab, para a conta listar repositórios. GitHub aparece conectada na conta fictícia ana, com Desconectar. GitLab aparece sem conexão, com Conectar. A chave da plataforma não aparece nessa aba, nem um token. O desenho não inventa a tela de OAuth. O app de nuvem continua listando GitHub por `GET /v1/repositories` e os outros hospedeiros por URL colada. Bitbucket e Azure não entram nesta aba.

MCP e plugins segue a tela do Cursor. MCP lista os servidores que o agente pode chamar. Cada linha mostra o nome, o alcance e o estado. O alcance é este computador, este projeto ou um plugin. Conectado mostra a quantidade de ferramentas. Precisa entrar pede Entrar. O que ainda não começou diz que começa no próximo agente. Ligar e Desligar trocam o estado. Novo servidor MCP pede o nome e a forma: neste computador ou por um endereço. O comando, o endereço e o segredo não aparecem. Plugins lista o que pode trazer servidores MCP, regras e skills. Cada linha mostra a origem: marketplace, repositório ou esta máquina, e se está ligado. Adicionar plugin oferece essas três origens. Os nomes do desenho são fictícios.

Skills lista as skills instaladas, em grupos: as do editor, as de cada plugin, as do agente e as da pasta da pessoa. Cada linha tem o nome, uma linha do que faz e Ligar ou Desligar. Desligar não apaga o arquivo. A pasta da pessoa começa vazia, com a frase «Nenhuma skill na sua pasta.» e o botão Adicionar skill. O clique pede o nome e inclui a linha nesse grupo. No desenho, os grupos Cursor, Plugin Atlassian e Agente mostram as skills desta máquina. A implementação lista as que estiverem instaladas, não esse catálogo fixo.

Pastas é o cadastro descrito acima. A escolhida fica marcada.

Temas são as três personalizações desta máquina, em cartões: Dark+ (em uso, barra azul), Cursor Dark (barra escura) e Cursor Light (claro). O cartão marcado tem contorno `#007FD4`.

File Icon Theme e Product Icon Theme são o mesmo controle do resto da janela, não o select nativo do navegador. A lista abre por cima, no fundo `#252526`, item marcado em `#04395E`. File Icon Theme começa em Material Icon Theme e oferece None, Minimal (Cursor), Seti (Cursor), Material Icon Theme e VSCode Icons. A escolha pinta a lista de arquivos, a aba do arquivo aberto e a busca por nome. Cada tema tem o desenho dele: pasta e TypeScript. None tira o ícone e deixa o nome. Product Icon Theme começa em Default, o único desta máquina, e não troca o ícone do arquivo.

App é a conexão que o celular já usa. Cabo e Wi-Fi mostra o endereço da casa e o segredo gerado aqui, com Copiar segredo e Gerar outro. O segredo não é a chave. Túnel começa desligado, com Ligar túnel e Verificar cloudflared. Ligado, o app usa o endereço de fora e o mesmo segredo. Os exemplos do desenho são fictícios.

Área de trabalho grava o lançador que abre esta cópia. O texto é «Grava um lançador que abre esta cópia. Uma alteração no código vale no próximo clique.» O botão é Criar atalho. O clique grava `workspace-agent.desktop` na área de trabalho, com o script desta cópia. Continua um lançador só. Não vira um atalho por conta, porque a troca de conta fica na aba Conta. Um instalador fica para depois.

### Extensões

A metade mostra a busca «Buscar extensões no Open VSX», a seção Instaladas e a seção Recomendadas. Cada item tem marca, nome, uma linha e o estado Ativa ou o botão Instalar. Os nomes do desenho são fictícios.

O marketplace é de cada produto. O VS Code guarda as suas extensões em `~/.vscode/extensions`. O Cursor guarda as suas em `~/.cursor/extensions`. Instalar num não instala no outro, e esta IDE não lê essas pastas para montar a lista. O marketplace do VS Code é da Microsoft e o termo reserva o catálogo aos produtos oficiais. Esta base é Code-OSS, então essa galeria não entra. A busca da metade consulta o Open VSX (`https://open-vsx.org`), o registro aberto em que os autores da comunidade também publicam a extensão da API do editor.

A extensão feita por uma pessoa é o mesmo pacote nos dois editores quando ela publica pela API pública. Aqui ela entra de novo: pelo Open VSX, quando o autor também publicou lá, ou pelo `.vsix` que já está na pasta do Cursor ou do VS Code nesta máquina. Esse arquivo instala uma cópia nesta IDE. A IDE não chama a galeria da Microsoft para buscá-lo. Extensão que usa API só do Cursor ou só do VS Code da Microsoft não roda.

Plugin de MCP, regra e skill é outro catálogo, o da aba MCP e plugins. A origem «marketplace» dessa aba é o catálogo de plugins, não a galeria de extensão de editor. Skill continua na aba Skills. Nenhuma das duas listas substitui a busca do Open VSX.

### Chat

Abas, uma conversa visível. No fim da faixa, o `+` fica na frente do ícone de histórico. O `+` abre outra. `×` fecha só aquela aba. O fio mostra os mesmos tipos de mensagem do chat do Cursor, não texto puro. O pedido fica num bloco `#2D2D2D` e pode ter código curto. O pensamento fica recolhido em «Pensou» e abre ao clique. A resposta em markdown tem ênfase, lista, código em linha, bloco com a linguagem e Copiar, tabela e citação `arquivo:linha`. A citação abre o arquivo. A ferramenta é uma linha com `›`: leu, buscou, editou com a conta `+` e `−`, executou comando, chamou MCP e falhou. A imagem gerada aparece no fio. O plano é um cartão com o nome do plano, a conta das tarefas, os passos feitos e o passo em andamento, e o botão Construir na mesma linha do nome. A pergunta tem alternativas, Outro, Pular e Continuar. Continuar grava a alternativa escolhida. O fio rola dentro da metade. O compositor é um cartão com o placeholder «Pedir uma continuação», os botões Agente e o modelo, e o envio circular claro.

Histórico abre a lista das conversas salvas, inclusive a aba que já foi fechada. Escolher uma abre a aba de novo com o fio intacto.

Agente abre o menu de modos, para cima: Agente (edita arquivos e executa comandos), Plan, Debug e Ask. O nome escolhido fica no botão.

O modelo abre o seletor do Cursor: busca «Buscar modelos...», Auto como padrão da conta, o modelo marcado e os parâmetros dele. No desenho o marcado é Grok 4.7, com Contexto 256K, Esforço Medium e Fast ligado, e os outros modelos desta conta: Composer 2.5, Sonnet 4.5, Opus 4.5 e Grok 4.6. A lista real vem da conta. O arranjo é o do desenho.

### Zoom

Ctrl e + aumentam. Ctrl e - diminuem. Cada passo é 0,1, entre 0,5 e 2. Ctrl e 0 volta a 1. O atalho vale para a janela inteira.

### Persistência

Cada conversa nasce com a pasta escolhida e a conta em uso. Trocar a pasta troca as abas abertas e o histórico pelos dessa pasta. Trocar a conta troca as abas e o histórico pelos dessa conta, dentro da pasta aberta. A outra conta continua ligada. Nada é apagado e nenhum fio muda de dono: a conversa da pasta e da conta anteriores volta quando as duas são escolhidas de novo. Um chat novo nasce na pasta escolhida agora e na conta em uso agora. O celular lista esse fio em Diretório local, e a run usa a chave dessa conta. Sair de uma conta tira só os fios dela.

Fechar a janela não apaga. Continuam as conversas, abertas ou só no histórico, a pasta escolhida, o arquivo aberto e as configurações. Essas conversas, nascidas neste processo, são as que o celular lista, continua e para em Diretório local. O chat já aberto no editor do Cursor não entra nessa lista. O processo que morre ao fechar a janela pequena de hoje não é o modelo desta IDE. A retomada depois de o processo cair continua em `retomar-conversa`. A memória só do processo, como está hoje, não cumpre este contrato.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
- O Open VSX não tem toda extensão que só existe na galeria da Microsoft. O caminho dessa extensão é o `.vsix` que o Cursor ou o VS Code já guardou nesta máquina.
