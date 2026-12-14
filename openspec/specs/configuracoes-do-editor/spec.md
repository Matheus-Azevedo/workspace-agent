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

A aba Repositórios SHALL oferecer a conexão com GitHub e com GitLab da conta em uso. GitHub SHALL aparecer conectada, com Desconectar. GitLab SHALL aparecer sem conexão, com Conectar. A chave da plataforma SHALL NOT aparecer nessa aba. Cada token em `repositorios.json` SHALL guardar a conta. Conectar SHALL abrir o navegador no perfil `browser/<id>/` dessa conta. O token de uma conta SHALL NOT servir à outra. A lista SHALL mostrar só as conexões da conta em uso. Relogar SHALL renovar o token no mesmo perfil e SHALL NOT apagar os outros tokens dessa conta. Sair SHALL tirar a conta da lista e SHALL deixar os tokens no disco. Apagar SHALL remover os tokens dessa conta.

#### Scenario: As duas conexões

- **WHEN** a pessoa abre Repositórios
- **THEN** vê GitHub conectada e GitLab sem conexão
- **THEN** a chave da plataforma não está nessa aba

#### Scenario: GitHub de cada conta

- **WHEN** a conta pessoal conecta um GitHub e a conta da empresa conecta outro
- **THEN** cada token fica com a sua conta
- **THEN** o navegador da conta pessoal não leva o cookie da empresa
- **WHEN** a conta em uso é a pessoal
- **THEN** a aba mostra a conexão pessoal
- **THEN** o token da empresa não é usado

### Requirement: MCP e plugins

A aba MCP e plugins SHALL listar os servidores MCP e os plugins da conta em uso. Um servidor SHALL mostrar o nome, o alcance e o estado. O alcance SHALL ser este computador, este projeto ou um plugin, dentro dessa conta. Conectado SHALL mostrar a quantidade de ferramentas. Novo servidor MCP SHALL pedir o nome e a forma, neste computador ou por um endereço, e SHALL ficar preso à conta em uso. Entrar SHALL abrir o navegador no perfil `browser/<id>/` dessa conta. Cada registro em `mcp.json` SHALL guardar a conta que entrou, o nome, o alcance, o estado e o segredo. O segredo de uma conta SHALL NOT servir à outra. Na mesma conta o nome SHALL ser único. Outra conta SHALL poder ter um servidor com o mesmo nome e o próprio segredo. A lista SHALL mostrar só os servidores da conta em uso. Os da outra conta SHALL continuar no arquivo, SHALL NOT aparecer e a run SHALL NOT chamá-los. A run SHALL chamar só os servidores ligados da conta em uso. A config stdio da run e o probe SHALL receber o ambiente da sessão gráfica do processo quando existir; o `env` gravado no servidor SHALL sobrescrever só as chaves que define; essas variáveis de sessão SHALL NOT ser gravadas em `mcp.json`. Comando `npx`/`node` e placeholders `${PLUGIN_DATA}` / `${PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_ROOT}` SHALL resolver para o Node do nvm ou da cópia do instalar, sem depender do PATH da sessão gráfica. O comando, o endereço, o env e o segredo SHALL NOT aparecer. Relogar SHALL renovar a sessão no mesmo perfil e SHALL NOT apagar servidores, tokens, conversas nem cookies. Sair SHALL tirar a conta da lista e SHALL deixar servidores, tokens, conversas e o perfil no disco, no mesmo id. Apagar SHALL remover os servidores, os tokens, as conversas e o perfil dessa conta. Os da outra conta SHALL continuar. Um plugin SHALL mostrar a origem, marketplace, repositório ou esta máquina, e SHALL poder ligar e desligar. Adicionar plugin SHALL oferecer essas três origens. O plugin instalado SHALL continuar nesta cópia. A entrada que ele pede SHALL ser a da conta que entrou.

#### Scenario: Servidores

- **WHEN** a pessoa abre MCP e plugins
- **THEN** vê um servidor conectado, um que precisa entrar e um que começa no próximo agente
- **THEN** o comando, o endereço e o segredo não estão na tela

#### Scenario: Plugins

- **WHEN** a pessoa abre MCP e plugins
- **THEN** vê um plugin ligado, vindo do marketplace, e um desligado, vindo desta máquina

#### Scenario: Jira de cada conta

- **WHEN** a conta pessoal entra num Jira e a conta da empresa entra noutro Jira
- **THEN** `mcp.json` guarda os dois, cada um com a sua conta e o seu segredo
- **WHEN** a conta em uso é a pessoal
- **THEN** a lista e a run veem o Jira pessoal
- **THEN** o Jira da empresa não aparece e não é chamado
- **WHEN** a conta em uso passa a ser a da empresa
- **THEN** a lista e a run veem o Jira da empresa
- **THEN** o segredo pessoal não é usado

#### Scenario: Relogar mantém o que está salvo

- **WHEN** a sessão do GitLab da conta pessoal vence e a pessoa entra de novo
- **THEN** o perfil `browser/<id>/` é o mesmo
- **THEN** o outro GitLab dessa conta, os servidores, os tokens e as conversas continuam

#### Scenario: Sair deixa salvo

- **WHEN** a pessoa sai da conta pessoal
- **THEN** a conta sai da lista
- **THEN** o perfil, os servidores, os tokens e as conversas dela continuam no disco, no mesmo id
- **THEN** o Jira da empresa continua
- **WHEN** a mesma conta entra de novo
- **THEN** o perfil e os logins que ainda valem estão lá

#### Scenario: Apagar remove o perfil

- **WHEN** a pessoa apaga a conta pessoal
- **THEN** o perfil, os servidores, os tokens e as conversas dessa conta saem
- **THEN** os da empresa continuam

### Requirement: Perfil do navegador

O login que fica no navegador SHALL usar o perfil `browser/<id>/` da conta em uso, definido em `janela-do-editor`. Esse perfil SHALL guardar o cookie de Entrar, de Conectar, do site que a run abre e da página `https://cursor.com/dashboard`. O link Abrir a conta no Cursor SHALL abrir nesse perfil. A run SHALL abrir site nesse perfil. O perfil SHALL NOT ser o do navegador do sistema e SHALL NOT ficar em `editor/`. Trocar de conta SHALL trocar o perfil e SHALL deixar o outro no disco. Relogar SHALL renovar a sessão nesse perfil e SHALL NOT apagá-lo. Sair SHALL deixar o perfil no disco. Apagar SHALL remover o perfil dessa conta.

#### Scenario: Dois logins no navegador

- **WHEN** a conta pessoal entra no Jira e a conta da empresa entra no Jira dela
- **THEN** cada cookie fica no `browser/<id>/` da sua conta
- **WHEN** a conta em uso muda
- **THEN** o navegador que abre é o da conta que passou a estar em uso
- **THEN** o cookie da outra conta não entra nesse navegador

### Requirement: Skills

A aba Skills SHALL listar as skills instaladas em grupos: as do editor, as de cada plugin, as do agente e as da pasta da pessoa. Cada linha SHALL mostrar o nome, uma linha do que faz e Ligar ou Desligar. Desligar SHALL NOT apagar o arquivo. A pasta da pessoa vazia SHALL dizer que não há skill sua e SHALL oferecer Adicionar skill. Adicionar skill SHALL pedir o nome e SHALL incluir a linha no grupo da pessoa. A lista SHALL ser a das skills instaladas, não um catálogo fixo.

#### Scenario: Grupos

- **WHEN** a pessoa abre Skills
- **THEN** vê as skills do editor, as do plugin, a do agente e a pasta sua vazia

#### Scenario: Desligar

- **WHEN** a pessoa desliga uma skill
- **THEN** o botão passa a Ligar
- **THEN** o arquivo da skill continua

### Requirement: Pasta escolhida

Configurações SHALL cadastrar pastas na aba Pastas, com nome, caminho, Retirar e Escolher pasta. A pasta escolhida SHALL ser a única cujos arquivos e worktrees do Cursor aparecem. A barra de título SHALL mostrar o nome dela. Arquivos SHALL NOT percorrer o disco fora das pastas cadastradas.

#### Scenario: Troca de pasta

- **WHEN** a pessoa escolhe outra pasta cadastrada
- **THEN** Arquivos passa a listar só os arquivos dessa pasta
- **THEN** Arquivos e a Source Control passam a mostrar só essa pasta

### Requirement: Conta e chave

A aba Conta SHALL guardar mais de uma conta do Cursor ao mesmo tempo. O clique numa conta SHALL trocar a conta em uso e SHALL NOT sair da outra. Cada conta SHALL ter Detalhes. Detalhes SHALL abrir a página dessa conta. A volta SHALL ser o texto Contas com a seta, sem botão cheio. A página SHALL ter inicial, nome, e-mail, plano, o consumo do período dessa conta, a renovação, o link Abrir a conta no Cursor e Sair, e a chave dessa conta, com Trocar e Apagar. O consumo SHALL ser o período da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O gasto de um agente SHALL NOT ocupar o lugar desse período. O editor SHALL NOT inventar esse número. Sem o sinal de limite desse período, a troca para o Composer SHALL NOT acontecer. Se a leitura falhar, a página SHALL dizer que não leu o consumo e o link SHALL permanecer. O link SHALL abrir `https://cursor.com/dashboard`, SHALL trazer o ícone de abrir fora e SHALL NOT ser um botão cheio. Sair SHALL tirar a conta da lista e SHALL deixar perfil, conversas, servidores e tokens no disco, no mesmo id. Relogar SHALL renovar a sessão sem apagar esses dados. Apagar SHALL remover a chave, o perfil, as conversas, os servidores e os tokens dessa conta. A chave SHALL NOT aparecer. Adicionar conta SHALL incluir outra sem sair das que já estão.

#### Scenario: Troca sem sair

- **WHEN** a pessoa clica numa conta que não está em uso
- **THEN** essa conta passa a estar em uso
- **THEN** a outra continua na lista

#### Scenario: Detalhes

- **WHEN** a pessoa clica em Detalhes
- **THEN** vê plano, o consumo de Auto e Composer, o consumo dos outros modelos, a renovação, o link Abrir a conta no Cursor e Sair
- **THEN** o link abre https://cursor.com/dashboard, não é um botão cheio e traz o ícone de abrir fora, a seta saindo do quadrado, na cor do link
- **THEN** a volta é o texto Contas com a seta, sem fundo e sem borda
- **THEN** o valor da chave não está na tela

#### Scenario: Consumo ilegível

- **WHEN** a leitura do período da conta falha
- **THEN** a página diz que não leu o consumo
- **THEN** o link Abrir a conta no Cursor continua

#### Scenario: Volta para a lista

- **WHEN** a pessoa aciona Contas na página da conta
- **THEN** a lista de contas volta
- **THEN** a conta que estava em uso continua em uso

### Requirement: Conexão do app

A aba App SHALL mostrar Cabo e Wi-Fi e Túnel. Cabo e Wi-Fi SHALL mostrar o endereço da casa e o segredo gerado neste computador, com Copiar segredo e Gerar outro, e SHALL dizer que o segredo não é a chave. Túnel SHALL começar desligado, com Ligar túnel e Verificar cloudflared. O segredo do túnel SHALL ser o mesmo.

#### Scenario: Aba App

- **WHEN** a pessoa abre App
- **THEN** vê o endereço da casa, o segredo e o túnel desligado
- **THEN** a chave da plataforma não está nessa aba

### Requirement: Área de trabalho

A aba Área de trabalho SHALL mostrar o texto «Grava um lançador que abre esta cópia. Uma alteração no código vale no próximo clique.» e o botão Criar atalho. O clique SHALL gravar o lançador desta cópia na área de trabalho. Esta aba SHALL NOT ser um instalador.

#### Scenario: Lançador

- **WHEN** a pessoa abre Área de trabalho
- **THEN** vê o texto do lançador e o botão Criar atalho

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

Cada aba SHALL gravar no diretório desta cópia definido em `janela-do-editor`. Conta SHALL gravar `accounts.json`. Pastas SHALL gravar `folders.json`. O modelo escolhido SHALL gravar `model.json`. App SHALL gravar `phone-secret.json`. Repositórios SHALL gravar `repositorios.json`, com a conta em cada token. O login de navegador SHALL ficar em `browser/<id>/`. MCP e plugins SHALL gravar `mcp.json`, com a conta em cada servidor. Skills SHALL gravar `skills.json`, só o interruptor, sem o texto da skill. Temas, zoom e layout SHALL ficar em `editor/` e SHALL NOT ir para esses JSON. A chave, o segredo e o token SHALL ter modo `0600` e SHALL NOT aparecer na tela nem no log.

#### Scenario: Aba grava o arquivo dela

- **WHEN** a pessoa troca a conta em uso, cadastra uma pasta, gera outro segredo ou desliga uma skill
- **THEN** `accounts.json`, `folders.json`, `phone-secret.json` e `skills.json` ficam na raiz do diretório desta cópia
- **THEN** a chave e o segredo estão em modo `0600`
- **THEN** o tema escolhido fica em `editor/`
