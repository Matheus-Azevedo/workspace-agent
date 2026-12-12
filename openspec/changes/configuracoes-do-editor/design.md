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
- Construir o conector de browser, Postman e Jira. O `/` pode listar o comando. O perfil que guarda o login de cada conta entra nesta change. O conector em si não.
- Subagentes, até o SDK local expôr o mesmo recurso.
- Transformar a Área de trabalho num instalador. Por enquanto ela continua o lançador desta cópia.
- Gravar um atalho de área de trabalho por conta. A troca na aba Conta substitui esse contorno. O lançador continua um só, desta cópia.
- Conectar Bitbucket, Azure ou outro hospedeiro. A pessoa pediu GitHub e GitLab.
- Usar o marketplace da Microsoft como galeria. A busca de extensões consulta o Open VSX.
- Listar sozinha as extensões já instaladas no Cursor ou no VS Code. Cada editor guarda a sua cópia.

## Decisions

### A tela do produto é o editor

`GET /` deixa de desenhar Configurações e Logs. O último ícone da faixa abre as abas. O processo continua dono de contas, pastas, modelo, segredo do celular, túnel e da API do celular. As rotas que as changes anteriores já usavam (`/chave`, `/pastas`, `/celular`, `/tunel`, `/atalho`, `/logs`) continuam a responder, para o processo seguir executando essas ações. A janela não abre essas rotas. A aba App mostra o segredo do celular, como o HTML e o cenário dessa aba pedem. A chave da plataforma, o token e o segredo de MCP não entram na tela nem no log.

### O desenho manda

`docs/design/editor.html` é a lei visual. Texto desta change só explica o comportamento. Se um implementador divergir do HTML, o HTML ganha. Ordem das abas, cópia, cores, o que cada clique abre e o arranjo de cada cartão são os do arquivo. Dados de Ana, `loja-api` e Farmácia digital são fictícios. A estrutura não é. O cartão do plano não é o selo do plano da conta: o nome e Construir ficam na mesma linha, e as tarefas ficam abaixo. A imagem gerada é uma prévia no fio, não um retângulo vazio. Os controles da janela ficam à direita da barra de título. O nome do programa e a pasta ficam juntos à esquerda, separados por um fio.

### Pastas

O produto só cadastra pastas. O cadastro fica em Configurações, aba Pastas: nome, caminho, Retirar e Escolher pasta. Não se navega o disco inteiro em Arquivos.

Escolher uma pasta nessa lista é a pasta aberta. Arquivos mostra só os arquivos dela. Worktree mostra só as árvores dela. A barra de título mostra o nome dessa pasta ao lado de `workspace-agent`. No desenho, `loja-api` começa escolhida, com `health.ts` e `app.ts`. Farmácia digital troca para `estoque.ts`, `pedido.ts` e as árvores `Farmácia digital` e `farmacia-estoque`.

### Configurações

Menu horizontal no topo da metade: Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App, Área de trabalho. Uma aba por vez.

O que a aba grava vai para a raiz do diretório desta cópia, definido em `janela-do-editor`: `$XDG_DATA_HOME/workspace-agent`, ou `~/.local/share/workspace-agent`. Conta escreve `accounts.json`. Pastas escreve `folders.json`. O modelo escolhido escreve `model.json`. App escreve `phone-secret.json`. Repositórios escreve `repositorios.json`, com a conta em cada token. MCP e plugins escreve `mcp.json`. O login do navegador fica em `browser/<id>/`. Skills escreve `skills.json`, só quais estão ligadas, sem o texto da skill. Chave, segredo do celular e token ficam em modo `0600`. Não aparecem na tela nem no log. Tema, zoom e layout não entram nesses JSON: a aba Temas escreve no `editor/`, o diretório de dados do Code-OSS desta cópia. O lançador da Área de trabalho continua na área de trabalho, não nesse diretório.

Conta guarda mais de uma conta do Cursor ao mesmo tempo. Os atalhos da área de trabalho eram o contorno: a maioria abria a conta pessoal e um abria a conta do trabalho. Aqui o clique numa conta troca a conta em uso e não sai da outra. A conta em uso é a que o processo usa numa run local nova. Cada linha tem Detalhes. Detalhes abre a página daquela conta e não troca a conta por si. A volta é o texto «Contas» com a seta, no topo, sem fundo e sem borda. Não é o botão cinza de Trocar nem de Apagar. A página tem inicial, nome, e-mail, plano, o consumo do período, a renovação, o link «Abrir a conta no Cursor» e Sair, e a chave dessa conta. O consumo vem da conta, o mesmo período que o Cursor lê em `GetCurrentPeriodUsage`: a barra de Auto e Composer, a barra dos outros modelos e, quando a conta tem limite, o gasto sob demanda. O gasto de um agente, em tokens, não ocupa esse lugar. Sem o sinal de limite desse período, o chat não troca para o Composer. O editor não calcula isso localmente e não mostra a chave junto. Se a leitura falhar, a página diz que não leu o consumo e o link continua. O link é texto, na cor de link, sem fundo de botão, com o ícone de abrir fora (a seta saindo do quadrado) e abre `https://cursor.com/dashboard`. No desenho os números são fictícios: Pessoal está em 41% de Auto e Composer, 100% dos outros modelos e $4 de $20 sob demanda. Sair tira só essa conta. Se ela era a em uso, a seguinte passa a estar em uso. A chave não aparece. Trocar e Apagar ficam nessa página. Adicionar conta inclui outra sem sair das que já estão e passa a usá-la. No desenho, Pessoal começa em uso e Empresa está ligada ao lado. Os nomes são fictícios. Não se usa o nome de um empregador.

Repositórios conecta GitHub e GitLab da conta em uso, para essa conta listar repositórios. GitHub aparece conectada na conta fictícia ana, com Desconectar. GitLab aparece sem conexão, com Conectar. A chave da plataforma não aparece nessa aba, nem um token. Cada token em `repositorios.json` guarda a conta. Conectar abre o perfil `browser/<id>/` dessa conta. O token de uma conta não serve à outra. O desenho não inventa a tela de OAuth. O app de nuvem continua listando GitHub por `GET /v1/repositories` e os outros hospedeiros por URL colada. Bitbucket e Azure não entram nesta aba.

O login que fica no navegador não usa o Chrome ou o Edge do dia a dia, e não fica dentro de `editor/`. Cada conta tem `browser/<id>/` no diretório desta cópia. Entrar num MCP, conectar GitHub ou GitLab, a run abrir um site e o link Abrir a conta no Cursor usam esse perfil. Trocar de conta troca o perfil e deixa o outro no disco. Relogar renova a sessão nesse perfil e não apaga cookie, conversa, servidor nem token. Sair tira a conta da lista e deixa o perfil no disco, no mesmo id. Apagar remove o perfil, os tokens e os servidores dessa conta.

MCP e plugins segue a tela do Cursor. A lista é a da conta em uso. Cada linha mostra o nome, o alcance e o estado. O alcance é este computador, este projeto ou um plugin, dentro dessa conta. Conectado mostra a quantidade de ferramentas. Precisa entrar pede Entrar. O que ainda não começou diz que começa no próximo agente. Ligar e Desligar trocam o estado. Novo servidor MCP pede o nome e a forma: neste computador ou por um endereço, e fica preso à conta em uso. O comando, o endereço e o segredo não aparecem.

`mcp.json` guarda, em cada servidor, a conta que entrou, o nome, o alcance, o estado e o segredo. O segredo de uma conta não serve à outra. Na mesma conta o nome é único. A conta pessoal e a da empresa podem ter, cada uma, um Jira com o próprio segredo, até com o mesmo nome. Trocar de conta troca a lista. A run chama só os servidores ligados da conta em uso. Sair deixa os servidores no disco. Apagar remove os dessa conta e deixa os da outra. O plugin instalado continua nesta cópia. A entrada que ele pede, como o Jira, é a da conta que clicou em Entrar. Os nomes do desenho são fictícios.

Skills lista as skills instaladas, em grupos: as do editor, as de cada plugin, as do agente e as da pasta da pessoa. Cada linha tem o nome, uma linha do que faz e Ligar ou Desligar. Desligar não apaga o arquivo. A pasta da pessoa começa vazia, com a frase «Nenhuma skill na sua pasta.» e o botão Adicionar skill. O clique pede o nome e inclui a linha nesse grupo. No desenho, os grupos Cursor, Plugin Atlassian e Agente mostram as skills desta máquina. A implementação lista as que estiverem instaladas, não esse catálogo fixo.

Pastas é o cadastro descrito acima. A escolhida fica marcada.

Temas são as três personalizações desta máquina, em cartões: Dark+ (em uso, barra azul), Cursor Dark (barra escura) e Cursor Light (claro). O cartão marcado tem contorno `#007FD4`.

File Icon Theme e Product Icon Theme são o mesmo controle do resto da janela, não o select nativo do navegador. A lista abre por cima, no fundo `#252526`, item marcado em `#04395E`. File Icon Theme começa em Material Icon Theme e oferece None, Minimal (Cursor), Seti (Cursor), Material Icon Theme e VSCode Icons. A escolha pinta a lista de arquivos, a aba do arquivo aberto e a busca por nome. Cada tema tem o desenho dele: pasta e TypeScript. None tira o ícone e deixa o nome. Product Icon Theme começa em Default, o único desta máquina, e não troca o ícone do arquivo.

App é a conexão que o celular já usa. Cabo e Wi-Fi mostra o endereço da casa e o segredo gerado aqui, com Copiar segredo e Gerar outro. O segredo não é a chave. Túnel começa desligado, com Ligar túnel e Verificar cloudflared. Ligado, o app usa o endereço de fora e o mesmo segredo. Os exemplos do desenho são fictícios.

Área de trabalho grava o lançador que abre esta cópia. O texto é «Grava um lançador que abre esta cópia. Uma alteração no código vale no próximo clique.» O botão é Criar atalho. O clique grava `workspace-agent.desktop` na área de trabalho, com o script desta cópia. Continua um lançador só. Não vira um atalho por conta, porque a troca de conta fica na aba Conta. Um instalador fica para depois.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
- O Open VSX não tem toda extensão que só existe na galeria da Microsoft. O caminho dessa extensão é o `.vsix` que o Cursor ou o VS Code já guardou nesta máquina.
