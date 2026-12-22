# espacos

## Purpose

Agrupar uma conta e um ou mais diretórios desta máquina num espaço, e abrir cada espaço em sua própria janela do editor.

## Requirements

### Requirement: Modelo de espaço

Um espaço SHALL ter id, nome, uma conta e um ou mais diretórios desta máquina. O primeiro diretório SHALL ser a raiz principal. O nome SHALL ser único entre os espaços e SHALL NOT ser vazio. O id SHALL nascer do nome e SHALL NOT mudar quando o nome muda. Cada diretório SHALL ter nome único dentro do espaço e caminho absoluto. O mesmo diretório SHALL poder estar em mais de um espaço. O domínio SHALL validar o espaço sem abrir socket, sem ler segredo e sem consultar o disco.

#### Scenario: Espaço aceito

- **WHEN** a pessoa cria `workspace-neoron` com uma conta e dois diretórios absolutos
- **THEN** o espaço é gravado com esses dois diretórios e o primeiro é a raiz principal

#### Scenario: Nome repetido

- **WHEN** a pessoa cria um espaço com o nome de outro que já existe
- **THEN** nada é gravado e o Início diz que já existe um espaço com esse nome

#### Scenario: Sem diretório

- **WHEN** a pessoa cria um espaço sem diretório
- **THEN** nada é gravado

#### Scenario: Domínio sem disco

- **WHEN** o domínio recebe um espaço com caminho relativo
- **THEN** o espaço é recusado e nenhum socket nem arquivo foi aberto pelo domínio

### Requirement: Dados do espaço

Cada espaço SHALL gravar em `espacos/<id>/`, dentro do diretório desta cópia: `espaco.json`, `conversations.json`, `mcp.json` com servidores e plugins, `plugins/`, `repositorios.json`, `skills.json`, `model.json`, `modelos.json` (a lista lida da conta, sem chave), `worktrees/` e `editor/`, que é o `--user-data-dir` da janela, com `extensions/`. Um espaço SHALL NOT ler nem gravar esses arquivos de outro espaço. `accounts.json`, `browser/<id da conta>/`, as skills da máquina e `pessoal/` SHALL ser compartilhados. A skill trazida por um plugin SHALL existir só nos espaços em que o plugin está instalado.

#### Scenario: Servidor de um espaço

- **WHEN** a pessoa adiciona um servidor MCP no espaço Neoron
- **THEN** o servidor fica em `espacos/<id de neoron>/mcp.json`
- **THEN** o espaço Inova não lista esse servidor e a run de Inova não o chama

#### Scenario: Conta compartilhada

- **WHEN** dois espaços usam a mesma conta
- **THEN** os dois leem a chave do mesmo `accounts.json`
- **THEN** os dois usam o mesmo `browser/<id da conta>/`

#### Scenario: Skill de plugin

- **WHEN** um plugin com uma skill está instalado só no espaço Neoron
- **THEN** a aba Skills de Neoron mostra essa skill
- **THEN** a aba Skills de Inova não mostra

#### Scenario: Skill da máquina

- **WHEN** há uma skill em `~/.agents/skills`
- **THEN** os dois espaços a listam
- **THEN** desligar essa skill em Neoron não a desliga em Inova

### Requirement: Escopo constante

O runtime de um espaço SHALL subir com o id do espaço e SHALL usar a conta e os diretórios desse espaço enquanto estiver no ar. O runtime SHALL NOT ler a pasta escolhida de `folders.json` nem a conta ativa de `accounts.json`. A porta do SDK SHALL NOT guardar uma conta corrente compartilhada entre pedidos.

#### Scenario: Outra conta ativa no arquivo

- **WHEN** o runtime do espaço Neoron está no ar e `accounts.json` marca outra conta como ativa
- **THEN** a run seguinte de Neoron usa a conta de Neoron

#### Scenario: Duas conversas em paralelo

- **WHEN** o espaço tem duas runs em curso
- **THEN** cada operação usa o cliente do agente dela, sem depender da última run usada

### Requirement: Várias raízes na run

A run de um espaço SHALL abrir com `cwd` na raiz principal e `dirs` nos outros diretórios do espaço. A conversa SHALL gravar o `cwd` e os `dirs` com que nasceu e SHALL retomar nesse `cwd`. Com `/worktree`, o checkout SHALL substituir só o diretório do repositório escolhido. As regras de `.cursor/rules` e os comandos de `.cursor/commands` SHALL vir de todos os diretórios do espaço.

#### Scenario: Run com dois diretórios

- **WHEN** o espaço tem os diretórios A e B e a pessoa manda um prompt
- **THEN** a porta recebe `cwd` A e `dirs` B

#### Scenario: Ordem trocada

- **WHEN** a conversa nasceu com raiz principal A e a pessoa põe B em primeiro lugar
- **THEN** a continuação dessa conversa retoma com `cwd` A

#### Scenario: Comandos das duas raízes

- **WHEN** A tem `/deploy` e B tem `/teste` em `.cursor/commands`
- **THEN** o menu `/` do espaço lista os dois

### Requirement: Um processo por espaço

Cada espaço SHALL ter no máximo um runtime no ar, garantido por lock em `espacos/<id>/espaco.lock`. Abrir um espaço que já tem janela SHALL trazer essa janela para a frente e SHALL NOT subir outro runtime. Abrir um espaço que está no ar sem janela SHALL abrir a janela nesse runtime. Um segundo runtime do mesmo espaço SHALL sair sem gravar nada.

#### Scenario: Atalho duas vezes

- **WHEN** a pessoa aciona o lançador de Neoron com a janela de Neoron aberta
- **THEN** a janela de Neoron vem para a frente
- **THEN** continua havendo um runtime de Neoron

#### Scenario: Dois espaços abertos

- **WHEN** a pessoa abre Neoron e depois Inova
- **THEN** as duas janelas ficam abertas juntas, cada uma com o seu runtime

### Requirement: Fechar encerra só o espaço

Fechar a janela de um espaço SHALL gravar as conversas e SHALL encerrar só o runtime desse espaço. Com run em curso, o runtime SHALL seguir sem janela até a run terminar e então SHALL encerrar. Fechar SHALL NOT encerrar o guia nem outro espaço.

#### Scenario: Fechar com outro espaço aberto

- **WHEN** Neoron e Inova estão abertos e a pessoa fecha Neoron
- **THEN** o runtime de Neoron encerra
- **THEN** a janela e o runtime de Inova continuam
- **THEN** o guia continua respondendo ao celular

#### Scenario: Fechar com run em curso

- **WHEN** a pessoa fecha Neoron com uma run em curso
- **THEN** a janela fecha e a run continua até terminar
- **THEN** depois disso o runtime de Neoron encerra

### Requirement: Início

O lançador geral SHALL abrir o Início e SHALL NOT abrir o editor direto. O Início SHALL listar os espaços e SHALL oferecer Abrir, Novo, Editar diretórios, Recriar atalho e Apagar espaço. Novo SHALL pedir nome, conta e diretórios, com o seletor de diretório desta máquina, e SHALL oferecer Adicionar conta sem sair do formulário. Criar espaço SHALL gravar o espaço e, na mesma ação, o lançador desse espaço na área de trabalho e no menu de aplicações. Esse lançador SHALL abrir o editor direto naquele espaço, sem passar pelo Início. Recriar atalho SHALL gravar de novo o lançador que foi apagado. Editar diretórios SHALL aceitar acrescentar, retirar e reordenar, e SHALL recusar deixar o espaço sem diretório. Apagar espaço SHALL pedir confirmação, SHALL remover `espacos/<id>/` e o lançador do espaço, e SHALL NOT apagar diretório nem conta. Abrir SHALL abrir o espaço e fechar o Início.

#### Scenario: Lançador geral

- **WHEN** a pessoa aciona o atalho `workspace-agent` da área de trabalho
- **THEN** abre o Início com a lista de espaços
- **THEN** nenhum editor de espaço abre

#### Scenario: Criar espaço

- **WHEN** a pessoa preenche nome, conta e dois diretórios e aciona Criar espaço
- **THEN** o Início lista o espaço novo
- **THEN** a área de trabalho e o menu de aplicações têm o lançador com o nome do espaço
- **THEN** o celular vê esse espaço na lista de pastas seguinte

#### Scenario: Lançador do espaço

- **WHEN** a pessoa aciona o lançador de um espaço
- **THEN** o editor abre com a conta e os diretórios desse espaço
- **THEN** o Início não aparece

#### Scenario: Apagar espaço

- **WHEN** a pessoa confirma apagar um espaço
- **THEN** `espacos/<id>/` sai do disco
- **THEN** os diretórios dele e a conta continuam

### Requirement: Janela identifica o espaço

A janela de um espaço SHALL abrir o `<nome>.code-workspace` do espaço, com os diretórios dele. A barra de título SHALL mostrar o nome do espaço e a cor dele. A barra de estado SHALL mostrar o nome do espaço. Configurar outra cor de tema SHALL NOT apagar a cor do espaço.

#### Scenario: Duas janelas lado a lado

- **WHEN** Neoron e Inova estão abertos
- **THEN** cada barra de título mostra o nome do seu espaço com a sua cor

#### Scenario: Troca de tema

- **WHEN** a pessoa troca o tema na aba Temas de Neoron
- **THEN** a barra de título de Neoron mantém a cor de Neoron

### Requirement: Migração sem perda

Na primeira subida sem `espacos/`, com `folders.json` ou `accounts.json` na raiz, o guia SHALL mover os arquivos antigos para `migracao-<data>/`, sem apagar, e SHALL gravar ali um índice dos pares (conta, pasta) que têm conversas. Nenhum espaço SHALL ser criado sozinho: o Início SHALL abrir vazio e SHALL mostrar «Dados da versão anterior», com cada par, o número de conversas e Criar espaço, que abre Novo espaço com a conta e o diretório já escolhidos. Ao criar um espaço cuja conta e um dos diretórios formam um par do índice, as conversas desse par SHALL entrar no espaço. Os servidores MCP, os plugins e os tokens antigos daquela conta SHALL ser copiados para o espaço, com a opção de não trazer. Conversa sem conta SHALL entrar no primeiro espaço criado com o diretório dela. O `editor/` antigo SHALL ir para o primeiro espaço criado depois da atualização, e os seguintes SHALL receber cópia das configurações e das extensões. `model.json` e `skills.json` antigos SHALL ser copiados para cada espaço novo. As worktrees de um diretório SHALL ir para o primeiro espaço com esse diretório. Cada conversa SHALL entrar em um espaço só. O que nenhum espaço adotou SHALL ficar em `migracao-<data>/` até a pessoa escolher «Descartar dados antigos», que pede confirmação e lista o que ainda não foi adotado. `accounts.json` SHALL continuar na raiz. Com `espacos/` já existente, a mudança dos arquivos SHALL NOT correr de novo.

#### Scenario: Início vazio com dados antigos

- **WHEN** há 2 contas, 6 pastas e 12 conversas em 3 pares de pasta e conta, e o guia sobe pela primeira vez
- **THEN** nenhum espaço existe
- **THEN** o Início mostra os 3 pares com o número de conversas de cada um
- **THEN** o `folders.json` e o `conversations.json` antigos estão em `migracao-<data>/` e `accounts.json` continua na raiz

#### Scenario: Espaço adota o par

- **WHEN** a pessoa cria o espaço Neoron com a conta `ana@neoron` e o diretório `neoron-direct`, e o par tem 5 conversas
- **THEN** as 5 conversas aparecem no histórico de Neoron
- **THEN** os servidores MCP e os tokens antigos de `ana@neoron` estão em Neoron
- **THEN** o par sai da lista de dados da versão anterior

#### Scenario: Segundo espaço com a mesma conta

- **WHEN** a pessoa cria depois o espaço Loja com a mesma conta e o diretório `loja-api`, que tem 2 conversas
- **THEN** Loja recebe as 2 conversas de `loja-api`
- **THEN** as conversas de Neoron continuam só em Neoron

#### Scenario: Descartar dados antigos

- **WHEN** sobra um par sem espaço e a pessoa confirma «Descartar dados antigos»
- **THEN** `migracao-<data>/` sai do disco
- **THEN** os espaços e `accounts.json` continuam

#### Scenario: Segunda subida

- **WHEN** `espacos/` já existe
- **THEN** os arquivos não são movidos de novo

### Requirement: Provedor claude descontinuado

Espaço ou conta gravados com `provider` `claude` SHALL continuar a ser lidos como `claude` e SHALL NOT ser lidos como `cursor`. O Início SHALL mostrar o espaço e a conta como «descontinuado», com a orientação de criar um espaço `claude-extension`. O espaço descontinuado SHALL NOT abrir, nem pelo Início, nem pelo lançador dele, e o runtime dele SHALL sair antes de gravar. O Início SHALL NOT oferecer, nele, Abrir, Escolher conta, Editar diretórios nem Recriar atalho; Apagar espaço SHALL continuar, com confirmação. Na conta, SHALL continuar Sair e Apagar, e SHALL NOT haver Trocar. O app SHALL NOT apagar nem regravar `espaco.json`, `conversations.json`, os arquivos de conversa, `espacos/<id>/claude/` nem o registro da conta por causa da descontinuação. A chave e a chave Admin dessa conta SHALL NOT sair em pedido nenhum. O servidor SHALL recusar criar conta `claude`, criar espaço com conta `claude`, dar conta `claude` a um espaço e trocar a chave de uma conta `claude`. Numa conta descontinuada com chave Admin gravada, Contas SHALL avisar que Apagar a remove.

#### Scenario: Espaço legado não abre

- **WHEN** há `espacos/pesquisa/espaco.json` com `provider` `claude` e a pessoa abre o Início
- **THEN** o espaço Pesquisa aparece como descontinuado, sem Abrir, com a orientação de criar um espaço `claude-extension`
- **WHEN** o pedido de abrir esse espaço chega ao servidor
- **THEN** nenhum runtime sobe e nenhum arquivo do espaço muda

#### Scenario: Lançador antigo

- **WHEN** a pessoa aciona o lançador de um espaço descontinuado
- **THEN** o runtime sai sem gravar e a mensagem diz que o provedor foi descontinuado

#### Scenario: Conta legada não vira Cursor

- **WHEN** `accounts.json` tem uma conta com `provider` `claude` e o Início é aberto
- **THEN** Contas a mostra como descontinuada
- **THEN** nenhum pedido a `api.cursor.com` leva a chave dela
- **THEN** o registro continua com `provider` `claude`

#### Scenario: Chave Admin parada

- **WHEN** `accounts.json` tem uma conta `claude` com `adminKey` e a pessoa abre Contas
- **THEN** a conta diz que Apagar remove a chave Admin gravada
- **THEN** o valor da chave não está na tela

#### Scenario: Criar recusado

- **WHEN** chega `addAccount` com `provider` `claude`, ou a criação de um espaço com uma conta `claude`
- **THEN** o pedido é recusado e nada é gravado

#### Scenario: Apagar pela pessoa

- **WHEN** a pessoa confirma Apagar espaço num espaço descontinuado
- **THEN** `espacos/<id>/` e o lançador saem, como num espaço qualquer
