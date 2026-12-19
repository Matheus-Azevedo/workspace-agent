# configuracoes-do-editor

## Purpose

As configurações do produto ficam no último ícone do editor. Cada aba grava no diretório desta cópia. O processo continua dono das contas, das pastas, do modelo, do segredo do celular, do túnel e da API do celular.

## Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` à risca. Ordem, cópia, cores e o que cada clique abre SHALL ser os desse arquivo. Dado fictício do desenho SHALL NOT virar nome fixo de produto.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML
- **THEN** a tela construída fica igual ao HTML

### Requirement: Repositórios

A aba Repositórios SHALL oferecer a conexão com GitHub e com GitLab do espaço. Cada token em `espacos/<id>/repositorios.json` SHALL guardar a conta do espaço. Conectar SHALL abrir o navegador no perfil `browser/<id da conta>/`. O token de um espaço SHALL NOT servir a outro espaço. A lista SHALL mostrar só as conexões do espaço. A chave da plataforma SHALL NOT aparecer nessa aba.

#### Scenario: GitHub de cada espaço

- **WHEN** o espaço Neoron conecta um GitHub e o espaço Inova conecta outro
- **THEN** cada token fica no seu espaço
- **THEN** a aba de Neoron não mostra a conexão de Inova
- **THEN** a run de Neoron não usa o token de Inova

### Requirement: MCP e plugins

A aba MCP e plugins SHALL listar os servidores MCP e os plugins do espaço. Um servidor SHALL mostrar o nome, o alcance e o estado. Conectado SHALL mostrar a quantidade de ferramentas. Novo servidor MCP SHALL pedir o nome e a forma, neste computador ou por um endereço, e SHALL ficar no espaço, com a conta do espaço. Entrar SHALL abrir o navegador no perfil `browser/<id da conta>/`. Cada registro em `espacos/<id>/mcp.json` SHALL guardar a conta, o nome, o alcance, o estado e o segredo. No mesmo espaço o nome SHALL ser único. Outro espaço SHALL poder ter um servidor com o mesmo nome e o próprio segredo. A run SHALL chamar só os servidores ligados do espaço. A config stdio da run e o probe SHALL receber o ambiente da sessão gráfica do processo quando existir; o `env` gravado no servidor SHALL sobrescrever só as chaves que define; essas variáveis de sessão SHALL NOT ser gravadas em `mcp.json`. Comando `npx`/`node` e placeholders `${PLUGIN_DATA}` / `${PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_ROOT}` SHALL resolver para o Node do nvm ou da cópia do instalar, sem depender do PATH da sessão gráfica. O comando, o endereço, o env e o segredo SHALL NOT aparecer. Um plugin SHALL mostrar a origem, marketplace, repositório ou esta máquina, e SHALL poder ligar e desligar. Adicionar plugin SHALL oferecer essas três origens. O plugin instalado SHALL ficar em `espacos/<id>/plugins/`, e as skills dele SHALL existir só nesse espaço.

#### Scenario: Servidores

- **WHEN** a pessoa abre MCP e plugins
- **THEN** vê um servidor conectado, um que precisa entrar e um que começa no próximo agente
- **THEN** o comando, o endereço e o segredo não estão na tela

#### Scenario: Plugins

- **WHEN** a pessoa abre MCP e plugins
- **THEN** vê um plugin ligado, vindo do marketplace, e um desligado, vindo desta máquina

#### Scenario: Jira de cada espaço

- **WHEN** o espaço Neoron entra num Jira e o espaço Inova entra noutro Jira
- **THEN** cada `mcp.json` guarda o seu, com o seu segredo
- **THEN** a lista e a run de Neoron veem só o Jira de Neoron
- **THEN** o segredo de Inova não é usado em Neoron

### Requirement: Perfil do navegador

O login que fica no navegador SHALL usar o perfil `browser/<id>/` da conta do espaço, definido em `janela-do-editor`. Esse perfil SHALL guardar o cookie de Entrar, de Conectar, do site que a run abre e da página `https://cursor.com/dashboard`. O link Abrir a conta no Cursor SHALL abrir nesse perfil. A run SHALL abrir site nesse perfil. O perfil SHALL NOT ser o do navegador do sistema e SHALL NOT ficar em `editor/`. Dois espaços da mesma conta SHALL usar o mesmo perfil. Apagar a conta, no Início, SHALL remover o perfil.

#### Scenario: Dois espaços, duas contas

- **WHEN** o espaço Neoron entra no Jira e o espaço Inova, de outra conta, entra no Jira dela
- **THEN** cada cookie fica no `browser/<id>/` da sua conta
- **THEN** o navegador de Neoron não leva o cookie de Inova

### Requirement: Skills

A aba Skills SHALL listar as skills instaladas em grupos: as do editor, as de cada plugin, as do agente e as da pasta da pessoa. Cada linha SHALL mostrar o nome, uma linha do que faz e Ligar ou Desligar. Desligar SHALL NOT apagar o arquivo. A pasta da pessoa vazia SHALL dizer que não há skill sua e SHALL oferecer Adicionar skill. Adicionar skill SHALL pedir o nome e SHALL incluir a linha no grupo da pessoa. A lista SHALL ser a das skills instaladas, não um catálogo fixo.

#### Scenario: Grupos

- **WHEN** a pessoa abre Skills
- **THEN** vê as skills do editor, as do plugin, a do agente e a pasta sua vazia

#### Scenario: Desligar

- **WHEN** a pessoa desliga uma skill
- **THEN** o botão passa a Ligar
- **THEN** o arquivo da skill continua

### Requirement: Conta e chave

A aba de conta da janela de um espaço SHALL ser Detalhes da conta do espaço. Num espaço Cursor, ela SHALL ter inicial, nome, e-mail, plano, o consumo do período dessa conta, a renovação, o link Abrir a conta no Cursor e a chave dessa conta, com Trocar. Num espaço Claude, ela SHALL ser como em «Detalhes da conta Claude». Trocar SHALL renovar a chave da mesma conta, como em `chave`. A aba SHALL NOT listar outras contas, SHALL NOT trocar de conta e SHALL NOT oferecer Adicionar, Sair nem Apagar conta, que ficam em Contas, no Início. O consumo SHALL ser o período da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O gasto de um agente SHALL NOT ocupar o lugar desse período. O editor SHALL NOT inventar esse número. Sem o sinal de limite desse período, a troca para o Composer SHALL NOT acontecer. Se a leitura falhar, a página SHALL dizer que não leu o consumo e o link SHALL permanecer. O link SHALL abrir `https://cursor.com/dashboard`, SHALL trazer o ícone de abrir fora e SHALL NOT ser um botão cheio. A chave SHALL NOT aparecer.

#### Scenario: Detalhes

- **WHEN** a pessoa abre a aba de conta na janela de um espaço Cursor
- **THEN** vê plano, o consumo de Auto e Composer, o consumo dos outros modelos, a renovação, o link Abrir a conta no Cursor e Trocar
- **THEN** não vê lista de contas, Adicionar, Sair nem Apagar
- **THEN** o valor da chave não está na tela

#### Scenario: Consumo ilegível

- **WHEN** a leitura do período da conta falha
- **THEN** a página diz que não leu o consumo
- **THEN** o link Abrir a conta no Cursor continua

#### Scenario: Detalhes no espaço Claude

- **WHEN** a pessoa abre a aba de conta na janela de um espaço Claude
- **THEN** não vê plano, consumo do Cursor nem o link Abrir a conta no Cursor
- **THEN** nenhum pedido sai para `api.cursor.com`

### Requirement: Conexão do app

A janela de um espaço SHALL NOT ter a aba App. Cabo e Wi-Fi, o segredo, Gerar outro, o túnel e Verificar cloudflared SHALL ficar na seção Celular do Início, como em `celular` e `tunel`.

#### Scenario: Sem aba App

- **WHEN** a pessoa abre Configurações na janela de um espaço
- **THEN** não há aba App
- **THEN** o segredo do celular não aparece na janela

### Requirement: Área de trabalho

A aba Área de trabalho da janela de um espaço SHALL mostrar o texto «Grava de novo o lançador que abre este espaço.» e o botão Recriar atalho deste espaço. O clique SHALL gravar o lançador do espaço como em `atalho`. Esta aba SHALL NOT ser um instalador. Instalar este computador SHALL ficar no Início.

#### Scenario: Lançador do espaço

- **WHEN** a pessoa aciona Recriar atalho deste espaço
- **THEN** a área de trabalho e o menu recebem o lançador do espaço

### Requirement: Temas e ícones

A aba Temas SHALL oferecer os três temas desta máquina: Dark+, Cursor Dark e Cursor Light. O marcado SHALL ter contorno `#007FD4`. File Icon Theme e Product Icon Theme SHALL ser o controle desenhado, com a lista por cima. File Icon Theme SHALL começar em Material Icon Theme. Product Icon Theme SHALL começar em Default. O tema de ícone de arquivo SHALL pintar a lista de arquivos, a aba do arquivo aberto e a busca por nome. None SHALL deixar só o nome. Product Icon Theme SHALL NOT trocar o ícone do arquivo.

#### Scenario: Lista de ícones de arquivo

- **WHEN** a pessoa abre File Icon Theme
- **THEN** a lista tem None, Minimal (Cursor), Seti (Cursor), Material Icon Theme e VSCode Icons
- **THEN** Material Icon Theme está marcado
- **THEN** a árvore mostra a pasta e os arquivos TypeScript com o ícone do Material

#### Scenario: Troca o tema de ícone

- **WHEN** a pessoa escolhe outro tema de ícone de arquivo
- **THEN** a lista, a aba aberta e a busca passam a usar o ícone desse tema
- **WHEN** a pessoa escolhe None
- **THEN** a lista fica só com os nomes

### Requirement: Arquivos que cada aba grava

Cada aba da janela de um espaço SHALL gravar em `espacos/<id>/`, definido em `janela-do-editor`. O modelo escolhido SHALL gravar `model.json`. Repositórios SHALL gravar `repositorios.json`, com a conta em cada token. MCP e plugins SHALL gravar `mcp.json`, com a conta em cada servidor. Skills SHALL gravar `skills.json`, só o interruptor, sem o texto da skill. Trocar, em Detalhes, SHALL gravar `accounts.json` na raiz, sob `accounts.lock`. O login de navegador SHALL ficar em `browser/<id>/`. Temas, zoom e layout SHALL ficar em `espacos/<id>/editor/` e SHALL NOT ir para esses JSON. A chave, o segredo e o token SHALL ter modo `0600` e SHALL NOT aparecer na tela nem no log.

#### Scenario: Aba grava o arquivo dela

- **WHEN** a pessoa desliga uma skill e escolhe outro tema no espaço Neoron
- **THEN** `skills.json` muda só em `espacos/<id de neoron>/`
- **THEN** o tema escolhido fica em `espacos/<id de neoron>/editor/`
- **THEN** o espaço Inova não muda

### Requirement: Provedor da conta

Cada conta em `accounts.json` SHALL ter o provedor `cursor` ou `claude` no campo `provider`. Conta sem o campo SHALL ser lida como `cursor`. O arquivo SHALL continuar `0600` e cada gravação SHALL segurar `accounts.lock`. A cópia da chave no topo do arquivo SHALL existir só para conta `cursor`. Num espaço Claude, nada que fala com `api.cursor.com` SHALL receber chave.

#### Scenario: Arquivo de hoje

- **WHEN** `accounts.json` tem uma conta sem `provider`
- **THEN** essa conta é do Cursor
- **THEN** os espaços dela funcionam como antes

#### Scenario: Topo sem a chave Claude

- **WHEN** o campo `active` de `accounts.json` aponta para uma conta Claude
- **THEN** o topo de `accounts.json` não tem `key`

#### Scenario: Espaço Claude sem chave do Cursor

- **WHEN** a janela de um espaço Claude pede a lista de modelos, o consumo e o chat
- **THEN** nenhum pedido a `api.cursor.com` sai com chave

### Requirement: Conta Claude no Início

Adicionar conta, em Contas no Início e no formulário de Novo espaço, SHALL perguntar o provedor: Cursor ou Claude. Contas SHALL mostrar o provedor de cada conta. A conta Claude SHALL pedir nome e chave da API do Console da Anthropic. Antes de gravar, o processo SHALL conferir a chave na Anthropic. Chave recusada, proibida ou sem rede SHALL NOT ser gravada e a tela SHALL dizer por quê. Trocar, em Detalhes, SHALL conferir a nova chave antes de substituir a antiga e SHALL pedir a confirmação de que a chave é da mesma organização, porque a Anthropic não diz a organização. A chave SHALL NOT aparecer na tela, inteira ou em pedaço. Apagar, em Contas, SHALL remover a chave, a chave Admin, o perfil e o gasto dessa conta, e SHALL deixar os espaços dela sem conta, com as conversas e `espacos/<id>/claude/`. Apagar um espaço SHALL remover `espacos/<id>/claude/`. Sair SHALL deixar o gasto e os espaços no disco. A conta do Cursor SHALL ser adicionada como na `espacos`.

#### Scenario: Chave aceita

- **WHEN** a pessoa adiciona em Contas a conta Claude `pessoal` e a Anthropic aceita a chave
- **THEN** `accounts.json` tem a conta `pessoal` com `provider` `claude`
- **THEN** Contas mostra `pessoal` com o rótulo Claude
- **THEN** a chave não aparece na tela

#### Scenario: Conta Claude no Novo espaço

- **WHEN** a pessoa adiciona a conta Claude dentro do formulário de Novo espaço e a Anthropic aceita a chave
- **THEN** a conta aparece na escolha do espaço
- **THEN** o espaço criado com ela é Claude

#### Scenario: Chave recusada

- **WHEN** a Anthropic responde 401 para a chave
- **THEN** nada é gravado
- **THEN** a tela diz que a chave foi recusada

#### Scenario: Sem rede

- **WHEN** a conferência não alcança a Anthropic
- **THEN** nada é gravado
- **THEN** a tela diz que não conseguiu conferir a chave

#### Scenario: Trocar com chave ruim

- **WHEN** a pessoa troca, em Detalhes, a chave de uma conta Claude e a nova é recusada
- **THEN** a chave antiga continua gravada

#### Scenario: Trocar pede confirmação

- **WHEN** a Anthropic aceita a nova chave da conta Claude
- **THEN** a tela pede a confirmação de que a chave é da mesma organização antes de gravar
- **THEN** sem a confirmação, a chave antiga continua

#### Scenario: Apagar conta Claude

- **WHEN** a pessoa apaga em Contas a conta Claude `pessoal`, usada pelo espaço Pesquisa
- **THEN** a conta, a chave e o gasto de `pessoal` saem do disco
- **THEN** Pesquisa fica sem conta, com as conversas e `espacos/pesquisa/claude/`
- **THEN** as contas do Cursor continuam

### Requirement: Detalhes da conta Claude

Detalhes, na janela de um espaço Claude, SHALL mostrar inicial, nome, provedor, «Chave gravada» e Trocar, e SHALL NOT mostrar Relogar, Apagar nem Sair. SHALL mostrar o gasto das runs da conta no mês, em todos os espaços dela e, com chave Admin gravada, o gasto da organização no mês, cada um com o rótulo do que mede. Sem chave Admin, SHALL mostrar o link de texto «Adicionar chave Admin». SHALL dizer «O resto do consumo (créditos, teto mensal e limites) fica no Console da Anthropic.» e trazer o link `https://platform.claude.com/` com o ícone de abrir fora, sem botão cheio. SHALL NOT mostrar plano, percentagem, renovação, sessão nem semanal. SHALL NOT ler o consumo no Cursor.

#### Scenario: Detalhes sem chave Admin

- **WHEN** a pessoa abre Detalhes num espaço Claude cuja conta não tem chave Admin
- **THEN** vê o gasto das runs da conta, a frase do Console e o link
- **THEN** vê «Adicionar chave Admin» e não vê a linha da organização
- **THEN** não vê plano, percentagem, renovação, sessão nem semanal
- **THEN** não vê Relogar
- **THEN** o valor da chave não está na tela
- **THEN** nenhum pedido sai para `api.cursor.com` nem para a Anthropic

### Requirement: Gasto das runs da conta

O gasto SHALL ser da conta, não do espaço. Ao fim de cada resposta da run Claude, o runtime SHALL somar o custo e os tokens do `ResultMessage` em `claude-spend.json`, na raiz da cópia, ao lado de `accounts.json`, por conta e por mês UTC. Cada gravação SHALL segurar `claude-spend.lock`. O arquivo SHALL NOT ter chave, segredo, prompt, espaço nem caminho. Detalhes, em qualquer espaço da conta, SHALL mostrar a soma do mês corrente como «Gasto das runs desta conta em <mês>», em dólar, com «(estimativa)», e os tokens de entrada, saída e cache. Apagar a conta SHALL tirá-la do arquivo. Sair e apagar um espaço SHALL deixá-la.

#### Scenario: Soma do mês

- **WHEN** duas runs da conta Claude `pessoal` terminam em dezembro, com US$ 0,10 e US$ 0,25
- **THEN** `claude-spend.json` tem `pessoal`, mês `2026-12`, com 0,35 e duas runs
- **THEN** Detalhes mostra «US$ 0,35 (estimativa)»

#### Scenario: Mês sem run

- **WHEN** a conta Claude não tem run no mês corrente
- **THEN** Detalhes diz «Nenhuma run Claude neste mês.»

#### Scenario: Dois espaços da mesma conta

- **WHEN** a conta Claude `pessoal` é usada pelos espaços Pesquisa e Loja Claude, e uma run de US$ 0,10 termina em cada um ao mesmo tempo
- **THEN** `claude-spend.json` tem `pessoal` com US$ 0,20 e duas runs
- **THEN** Detalhes mostra o mesmo valor nas duas janelas

#### Scenario: Run do Cursor

- **WHEN** uma run do Cursor termina
- **THEN** `claude-spend.json` não muda

#### Scenario: Apagar tira o gasto

- **WHEN** a pessoa apaga em Contas a conta Claude `pessoal`
- **THEN** `pessoal` sai de `claude-spend.json`

### Requirement: Chave Admin da conta Claude

A chave Admin SHALL ser opcional. Antes de gravar, o processo SHALL conferi-la na API de uso e custo da Anthropic, e SHALL gravá-la só se for aceita. Ela SHALL ficar em `accounts.json` (`0600`), na conta Claude, gravada com `accounts.lock`, e SHALL valer para todos os espaços da conta. Ela SHALL NOT aparecer na tela, inteira ou em pedaço. O formulário SHALL dizer que a chave Admin vê e muda a organização inteira e que o workspace só a usa para ler o gasto. Trocar SHALL conferir a nova antes de substituir. Retirar SHALL apagar só a chave Admin. Apagar e Sair, em Contas, SHALL levar a chave Admin junto com a conta.

#### Scenario: Chave Admin aceita

- **WHEN** a pessoa grava uma chave Admin e a Anthropic responde 200
- **THEN** a conta Claude tem `adminKey` em `accounts.json`
- **THEN** Detalhes mostra «Chave Admin gravada», Trocar e Retirar, sem o valor

#### Scenario: Chave comum no campo Admin

- **WHEN** a Anthropic responde 401 ou 403 à chave colada no campo Admin
- **THEN** nada é gravado
- **THEN** a aba diz «Essa chave não é de administrador da organização.»

#### Scenario: Admin sem rede

- **WHEN** a conferência da chave Admin não alcança a Anthropic
- **THEN** nada é gravado
- **THEN** a aba diz que não conseguiu conferir a chave

#### Scenario: Retirar chave Admin

- **WHEN** a pessoa retira a chave Admin
- **THEN** a conta continua com a chave da run e sem `adminKey`
- **THEN** a linha da organização some de Detalhes

#### Scenario: Logs sem a chave Admin

- **WHEN** o valor da chave Admin aparece num texto que iria para Logs ou para o fio
- **THEN** o valor é escondido

### Requirement: Gasto da organização

Com chave Admin gravada, Detalhes SHALL mostrar «Gasto da organização em <mês>», lido em `GET /v1/organizations/analytics/cost` desde o início do mês UTC, em dólar, com «(antes dos créditos)» e «Atualizado até <data e hora>». A leitura SHALL rodar em segundo plano, com o estado de carregando que Detalhes já tem, e SHALL NOT repetir antes de 15 minutos para a mesma conta. Sem dado do mês, Detalhes SHALL dizer «Ainda sem dados do mês na Anthropic.». Se o relatório não estiver disponível para a organização, a leitura SHALL usar `GET /v1/organizations/cost_report`. Falha SHALL dizer «Não foi possível ler o gasto da organização.» e a resposta SHALL NOT ir para Logs.

#### Scenario: Valor lido

- **WHEN** a resposta traz `amount` `"1234"` e `data_refreshed_at`
- **THEN** Detalhes mostra «US$ 12,34 (antes dos créditos)» e a data de atualização

#### Scenario: Sem dados do mês

- **WHEN** a resposta traz `data` vazio e `data_refreshed_at` nulo
- **THEN** Detalhes diz «Ainda sem dados do mês na Anthropic.»

#### Scenario: Leitura guardada

- **WHEN** a pessoa abre Detalhes duas vezes em menos de 15 minutos
- **THEN** sai um pedido só para a Anthropic

#### Scenario: Relatório antigo

- **WHEN** a resposta diz que o relatório não está disponível para a organização
- **THEN** a leitura usa `GET /v1/organizations/cost_report` do mês

#### Scenario: Falha na leitura

- **WHEN** a Anthropic responde 500 ou a rede falha
- **THEN** Detalhes diz «Não foi possível ler o gasto da organização.»
- **THEN** Logs não traz a resposta nem a chave

### Requirement: MCP e plugins no espaço Claude

Num espaço Claude, a aba MCP e plugins SHALL mostrar os servidores e os plugins do espaço e SHALL funcionar como num espaço Cursor: adicionar, ligar, desligar, remover e Entrar. Um servidor chamado `workspace` SHALL ser recusado no espaço Claude, porque o nome é do servidor interno da run.

#### Scenario: Lista do espaço Claude

- **WHEN** a pessoa abre MCP e plugins no espaço Claude Pesquisa
- **THEN** a aba mostra só os servidores e plugins de Pesquisa
- **THEN** os de outros espaços continuam nos `mcp.json` deles

#### Scenario: Nome reservado

- **WHEN** a pessoa adiciona no espaço Claude um servidor chamado `workspace`
- **THEN** nada é gravado
- **THEN** a aba diz que o nome é reservado

### Requirement: Trazer de outro espaço

A aba MCP e plugins SHALL ter «Trazer de outro espaço», com os outros espaços de qualquer provedor. Escolher um espaço SHALL copiar para este espaço os servidores adicionados à mão e os plugins dele. O servidor copiado SHALL levar comando, argumentos, pasta, variáveis, endereço, transporte e cabeçalhos, exceto `Authorization`, e SHALL NOT levar `secret` nem `oauth`. O plugin instalado SHALL ter a pasta copiada para `plugins/` deste espaço e SHALL ser registrado no caminho novo. O plugin de Esta máquina SHALL ser registrado no mesmo caminho, sem cópia. O servidor e o plugin copiados SHALL chegar desligados. O servidor de endereço SHALL pedir Entrar. Nome que já existe neste espaço SHALL NOT ser copiado. A aba SHALL dizer quantos vieram e quantos já existiam. O espaço de origem SHALL NOT mudar, aberto ou fechado. Logs SHALL NOT trazer variável, cabeçalho nem token.

#### Scenario: Copiar sem token

- **WHEN** o espaço Cursor Loja tem o servidor `github` por endereço com login feito e a pessoa, no espaço Claude Pesquisa, traz de Loja
- **THEN** Pesquisa tem `github` desligado, com o mesmo endereço, sem `oauth` e sem `secret`
- **THEN** o estado de `github` pede Entrar
- **THEN** Loja continua com `github` ligado e com login

#### Scenario: Nome repetido

- **WHEN** este espaço já tem `postgres` e o espaço de origem também
- **THEN** o `postgres` deste espaço não muda
- **THEN** a aba diz que um já existia

#### Scenario: Plugin copiado

- **WHEN** o espaço de origem tem o plugin `docs`, instalado do catálogo, ligado
- **THEN** este espaço passa a ter `docs` desligado, numa cópia da pasta dentro de `plugins/` deste espaço
- **THEN** os servidores de `docs` aparecem neste espaço

#### Scenario: Origem apagada depois

- **WHEN** a pessoa trouxe `docs` de Loja e depois apaga o espaço Loja
- **THEN** `docs` continua funcionando neste espaço

### Requirement: Catálogo de plugins pelo provedor

A origem Marketplace SHALL ser o catálogo do provedor do espaço: `cursor/plugins` para espaço Cursor e `anthropics/claude-plugins-official` para espaço Claude. O rótulo SHALL dizer de qual catálogo é. Do catálogo Claude, o workspace SHALL instalar as fontes caminho relativo, `github`, `url` com `https://` e `git-subdir`, só com `git`, e SHALL NOT executar nada do plugin na instalação. As fontes `npm`, `archive` e `command` SHALL NOT ser instaladas e a linha SHALL dizer isso. A cópia do catálogo Claude SHALL ficar em `espacos/<id>/plugins/claude/<nome>/`. Do plugin, a run SHALL receber só os servidores MCP e as skills.

#### Scenario: Catálogo Claude

- **WHEN** o espaço é Claude e a pessoa busca no Marketplace
- **THEN** a lista vem de `anthropics/claude-plugins-official`

#### Scenario: Fonte github

- **WHEN** a pessoa instala do catálogo Claude um plugin com `source` `github`
- **THEN** o workspace clona o repositório em `plugins/claude/<nome>/` do espaço
- **THEN** o plugin aparece com as skills e os servidores dele

#### Scenario: Fonte recusada

- **WHEN** o plugin do catálogo Claude tem `source` `npm`
- **THEN** nada é instalado
- **THEN** a linha diz que essa fonte não é aceita aqui

### Requirement: Skills pelo provedor

A aba Skills SHALL mostrar e a run SHALL receber os grupos pelo provedor do espaço. Espaço Cursor: Cursor, Plugin, Agente e Suas. Espaço Claude: Claude (`~/.claude/skills`), Plugin, Agente e Suas. O grupo Cursor SHALL NOT entrar na run Claude. O grupo Claude SHALL NOT entrar na run do Cursor. O interruptor de cada skill SHALL continuar no `skills.json` do espaço, pelo nome.

#### Scenario: Espaço Claude

- **WHEN** o espaço é Claude e a pessoa abre Skills
- **THEN** vê os grupos Claude, Plugin, Agente e Suas
- **THEN** não vê o grupo Cursor

#### Scenario: Espaço Cursor

- **WHEN** o espaço é Cursor
- **THEN** vê os grupos Cursor, Plugin, Agente e Suas, como hoje

### Requirement: Interruptor das regras do Cursor

Num espaço Claude, a aba Skills SHALL ter o interruptor «Regras do Cursor na run Claude», ligado por padrão. Desligado SHALL ser gravado no `skills.json` do espaço como `"cursorRules": false`.

#### Scenario: Desligar as regras

- **WHEN** a pessoa desliga «Regras do Cursor na run Claude»
- **THEN** `skills.json` tem `"cursorRules": false`
- **THEN** a próxima run Claude abre sem as regras do Cursor
