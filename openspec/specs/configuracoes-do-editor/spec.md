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

A aba de conta da janela de um espaço SHALL ser Detalhes da conta do espaço. Num espaço Cursor, ela SHALL ter inicial, nome, e-mail, plano, o consumo do período dessa conta, a renovação, o link Abrir a conta no Cursor e a chave dessa conta, com Trocar. Num espaço com extensão, ela SHALL ser como em `claude-extensao`. Trocar SHALL renovar a chave da mesma conta, como em `chave`. A aba SHALL NOT listar outras contas, SHALL NOT trocar de conta e SHALL NOT oferecer Adicionar, Sair nem Apagar conta, que ficam em Contas, no Início. O consumo SHALL ser o período da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O gasto de um agente SHALL NOT ocupar o lugar desse período. O editor SHALL NOT inventar esse número. Sem o sinal de limite desse período, a troca para o Composer SHALL NOT acontecer. Se a leitura falhar, a página SHALL dizer que não leu o consumo e o link SHALL permanecer. O link SHALL abrir `https://cursor.com/dashboard`, SHALL trazer o ícone de abrir fora e SHALL NOT ser um botão cheio. A chave SHALL NOT aparecer.

#### Scenario: Detalhes

- **WHEN** a pessoa abre a aba de conta na janela de um espaço Cursor
- **THEN** vê plano, o consumo de Auto e Composer, o consumo dos outros modelos, a renovação, o link Abrir a conta no Cursor e Trocar
- **THEN** não vê lista de contas, Adicionar, Sair nem Apagar
- **THEN** o valor da chave não está na tela

#### Scenario: Consumo ilegível

- **WHEN** a leitura do período da conta falha
- **THEN** a página diz que não leu o consumo
- **THEN** o link Abrir a conta no Cursor continua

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

Cada conta em `accounts.json` SHALL ter no campo `provider` o valor `cursor` ou `claude-extension`. Conta sem o campo SHALL ser lida como `cursor`. O valor `claude`, já gravado, SHALL ser lido como descontinuado (ver `espacos`) e SHALL NOT ser lido como `cursor`. O arquivo SHALL continuar `0600` e cada gravação SHALL segurar `accounts.lock`. A cópia da chave no topo do arquivo SHALL existir só para conta `cursor`. Só a chave de conta `cursor` SHALL ir a `api.cursor.com`.

#### Scenario: Arquivo de hoje

- **WHEN** `accounts.json` tem uma conta sem `provider`
- **THEN** essa conta é do Cursor
- **THEN** os espaços dela funcionam como antes

#### Scenario: Topo sem a chave legada

- **WHEN** o campo `active` de `accounts.json` aponta para uma conta `claude`
- **THEN** o topo de `accounts.json` não tem `key`

### Requirement: Trazer de outro espaço

A aba MCP e plugins SHALL ter «Trazer de outro espaço», com os outros espaços que têm servidores e plugins do workspace, inclusive o descontinuado. Escolher um espaço SHALL copiar para este espaço os servidores adicionados à mão e os plugins dele. O servidor copiado SHALL levar comando, argumentos, pasta, variáveis, endereço, transporte e cabeçalhos, exceto `Authorization`, e SHALL NOT levar `secret` nem `oauth`. O plugin instalado SHALL ter a pasta copiada para `plugins/` deste espaço e SHALL ser registrado no caminho novo. O plugin de Esta máquina SHALL ser registrado no mesmo caminho, sem cópia. O servidor e o plugin copiados SHALL chegar desligados. O servidor de endereço SHALL pedir Entrar. Nome que já existe neste espaço SHALL NOT ser copiado. A aba SHALL dizer quantos vieram e quantos já existiam. O espaço de origem SHALL NOT mudar, aberto ou fechado. Logs SHALL NOT trazer variável, cabeçalho nem token.

#### Scenario: Copiar sem token

- **WHEN** o espaço Cursor Loja tem o servidor `github` por endereço com login feito e a pessoa, no espaço Pesquisa, traz de Loja
- **THEN** Pesquisa tem `github` desligado, com o mesmo endereço, sem `oauth` e sem `secret`
- **THEN** o estado de `github` pede Entrar
- **THEN** Loja continua com `github` ligado e com login

#### Scenario: Origem descontinuada

- **WHEN** a pessoa traz de um espaço descontinuado que tem o servidor `lint`
- **THEN** este espaço passa a ter `lint` desligado
- **THEN** nenhum arquivo do espaço de origem muda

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

A origem Marketplace SHALL ser o catálogo `cursor/plugins`, e o rótulo SHALL dizer de qual catálogo é. O workspace SHALL NOT consultar o catálogo da Anthropic.

#### Scenario: Catálogo do Cursor

- **WHEN** a pessoa busca no Marketplace
- **THEN** a lista vem de `cursor/plugins`
- **THEN** nenhum pedido sai para o catálogo da Anthropic

### Requirement: Skills pelo provedor

A aba Skills SHALL mostrar e a run SHALL receber os grupos Cursor, Plugin, Agente e Suas. SHALL NOT haver grupo lido de `~/.claude/skills`. O interruptor de cada skill SHALL continuar no `skills.json` do espaço, pelo nome.

#### Scenario: Espaço Cursor

- **WHEN** a pessoa abre Skills
- **THEN** vê os grupos Cursor, Plugin, Agente e Suas
- **THEN** não vê o grupo Claude nem o interruptor das regras do Cursor
