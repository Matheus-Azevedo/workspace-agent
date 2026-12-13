## ADDED Requirements

### Requirement: Worktree do Cursor no chat

A worktree SHALL ser a do Cursor na pasta escolhida. Ela SHALL identificar os repositórios git na pasta escolhida e nas subpastas (cada `.git`). A pasta principal do repositório SHALL permanecer intocada até a pessoa trazer o resultado. No chat do editor, `/worktree` SHALL continuar a conversa num checkout git isolado, `/apply-worktree` SHALL trazer as alterações para a pasta principal, `/delete-worktree` SHALL remover o checkout e `/best-of-n` SHALL dar um checkout a cada modelo. Com vários repositórios, o comando SHALL usar o nome ou caminho indicado, ou o único repositório quando só houver um. A preparação SHALL ler `.cursor/worktrees.json`, nas chaves `setup-worktree`, `setup-worktree-unix` e `setup-worktree-windows`. A faixa SHALL NOT ter um ícone Worktree.

#### Scenario: Comandos no chat

- **WHEN** a pessoa usa o chat do editor
- **THEN** `/worktree` continua a conversa num checkout fora da pasta principal
- **THEN** `/apply-worktree` traz as alterações para a pasta principal
- **THEN** `/delete-worktree` remove o checkout
- **THEN** `/best-of-n` dá um checkout a cada modelo

#### Scenario: Preparação da worktree

- **WHEN** o checkout é preparado
- **THEN** a preparação lê `.cursor/worktrees.json` nas chaves `setup-worktree`, `setup-worktree-unix` e `setup-worktree-windows`

#### Scenario: Git na pasta e nas subpastas

- **WHEN** a pasta escolhida não tem `.git` na raiz, mas uma ou mais subpastas têm
- **THEN** `/worktree` com um só repositório, ou com o nome do repositório, cria o checkout fora da pasta principal desse repositório

#### Scenario: Vários repositórios sem nome

- **WHEN** a pasta escolhida tem vários repositórios git e a pessoa manda `/worktree` sem nome
- **THEN** a conversa diz que há vários repositórios e pede o nome
- **THEN** nenhum checkout novo nasce só por essa mensagem

### Requirement: Source Control, Arquivos e Visualizador

A faixa SHALL ter Arquivos, Visualizador, Source Control, Terminal, Logs, Extensões e Configurações, nessa ordem. Source Control SHALL ser a nativa do Code-OSS, com o Git do workbench, e SHALL NOT ser reimplementada numa página da extensão. Arquivos e Source Control SHALL ocupar a metade esquerda inteira, sem o editor ao lado. O Visualizador SHALL mostrar só os arquivos abertos, na metade esquerda inteira. Abrir um arquivo SHALL levar ao Visualizador. Sem arquivo aberto, o Visualizador SHALL mostrar a marca vazia do editor. O chat SHALL continuar na outra metade, na mesma largura.

#### Scenario: Arquivos e Source Control inteiros

- **WHEN** a pessoa clica em Arquivos ou em Source Control
- **THEN** a metade esquerda mostra só esse painel
- **THEN** o editor não aparece ao lado

#### Scenario: Abrir um arquivo

- **WHEN** a pessoa abre um arquivo em Arquivos, em Source Control, no chat ou em Problemas
- **THEN** a metade esquerda passa ao Visualizador com esse arquivo
- **THEN** o ícone Visualizador fica marcado na faixa

#### Scenario: Visualizador vazio

- **WHEN** a pessoa abre o Visualizador sem arquivo aberto
- **THEN** a metade mostra a marca vazia do editor

### Requirement: Ícone da extensão no Open VSX

Cada extensão em Instaladas, em Recomendadas e na busca SHALL mostrar o ícone da ficha dessa extensão no Open VSX, o mesmo que a galeria mostra. O ícone genérico SHALL NOT cumprir esse lugar. Uma marca geométrica, uma letra ou um placeholder SHALL NOT cumprir o ícone.

#### Scenario: Lista e busca

- **WHEN** a pessoa vê Instaladas, Recomendadas ou o resultado da busca
- **THEN** cada item mostra o ícone da ficha dessa extensão no Open VSX

#### Scenario: Ícone genérico

- **WHEN** a janela mostra um ícone genérico, uma marca geométrica, uma letra ou um placeholder no lugar da ficha
- **THEN** esse ícone não cumpre o da galeria

#### Scenario: Sem a letra

- **WHEN** a pessoa abre Instaladas, Recomendadas ou a busca
- **THEN** o item mostra a imagem da ficha, e uma letra não ocupa esse lugar
- **THEN** a busca continua com o texto «Buscar extensões no Open VSX»

### Requirement: Barra de título

À esquerda, `workspace-agent`, um fio e o nome da pasta SHALL ficar juntos. No centro, a busca SHALL mostrar «Pesquisar arquivos por nome». Abrir a busca SHALL NOT encolher a barra nem empurrar a janela. Ctrl e P SHALL pesquisar os arquivos da pasta. Ctrl, Shift e P SHALL abrir os comandos. Ctrl e + SHALL aumentar a janela, Ctrl e - SHALL diminuir e Ctrl e 0 SHALL voltar ao tamanho.

#### Scenario: Nome e busca

- **WHEN** a janela abre com uma pasta
- **THEN** a esquerda mostra `workspace-agent`, o fio e o nome da pasta
- **THEN** o centro mostra «Pesquisar arquivos por nome»

#### Scenario: Atalhos sem empurrar a janela

- **WHEN** a pessoa pressiona Ctrl e P
- **THEN** a busca dos arquivos abre e a barra conserva a altura
- **WHEN** a pessoa pressiona Ctrl e +, Ctrl e - ou Ctrl e 0
- **THEN** o tamanho da janela muda e Ctrl e 0 devolve o tamanho anterior

#### Scenario: Sem o rótulo de desenvolvimento

- **WHEN** a barra de título está visível
- **THEN** a esquerda junta `workspace-agent`, o fio e o nome da pasta, e o centro mostra «Pesquisar arquivos por nome»
- **THEN** Ctrl e P abre essa busca e Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela

### Requirement: Logs da metade

Logs SHALL ocupar a metade da esquerda e SHALL listar a ação mais recente primeiro, sem chave, sem segredo, sem URL do túnel e sem prompt.

#### Scenario: Lista

- **WHEN** a pessoa abre Logs
- **THEN** a ação mais recente aparece primeiro
- **THEN** a lista não traz chave, segredo, URL do túnel nem prompt

#### Scenario: Sem só o título

- **WHEN** a pessoa abre Logs
- **THEN** a lista traz as ações, a mais recente primeiro, e não fica só no título

### Requirement: Barra azul

A barra SHALL ter 22 px e a cor `#007ACC`. SHALL oferecer checkout, problemas, ir para a linha, recuo, codificação, fim de linha e linguagem. Problemas SHALL abrir na metade da esquerda.

#### Scenario: Problemas na metade da esquerda

- **WHEN** a pessoa aciona problemas na barra
- **THEN** a lista de problemas ocupa a metade da esquerda
- **THEN** a barra permanece azul, com 22 px

#### Scenario: Sem pasta aberta

- **WHEN** a barra está visível sem pasta aberta
- **THEN** a cor continua `#007ACC`, com 22 px
- **THEN** acionar problemas abre a lista na metade da esquerda

### Requirement: Modos e fio do chat

Os modos Agente, Plan, Debug e Ask SHALL ficar fechados e SHALL abrir ao clique, cada um com a linha de descrição do desenho. O fio SHALL mostrar markdown, pensamento, plano, pergunta com alternativas e linhas de ferramenta. A barra do fio SHALL ser fina, sem trilho, com o polegar arredondado. O aviso de limite SHALL ficar na mesma largura do compositor. O modelo marcado SHALL mostrar os parâmetros.

#### Scenario: Modos fechados

- **WHEN** a pessoa não clicou o modo
- **THEN** Agente, Plan, Debug e Ask não ficam abertos no compositor
- **WHEN** a pessoa clica o modo
- **THEN** cada modo mostra a linha de descrição

#### Scenario: Fio e aviso

- **WHEN** há uma conversa
- **THEN** o fio mostra os tipos de mensagem do desenho e a barra fina
- **THEN** o aviso «Trocou para o Composer. O limite dos outros modelos acabou.» tem a largura do compositor

#### Scenario: Compositor fechado

- **WHEN** a metade do chat está visível e a pessoa não clicou o modo
- **THEN** os quatro modos não ficam abertos
- **THEN** o aviso, o fio e os parâmetros do modelo marcado cabem na largura do compositor

### Requirement: Árvore de Arquivos

A listagem SHALL mostrar a árvore da pasta com o tema de ícone. A barra do editor SHALL ter Open Changes.

#### Scenario: Árvore

- **WHEN** a pessoa abre Arquivos numa pasta
- **THEN** a árvore mostra os arquivos com o tema de ícone

#### Scenario: Pasta escolhida

- **WHEN** a pessoa abre Arquivos com a pasta escolhida
- **THEN** a listagem mostra a árvore dessa pasta

### Requirement: Detalhes da conta

Detalhes SHALL mostrar o consumo do período, ou a frase de que não leu, o link azul «Abrir a conta no Cursor» com o ícone de abrir fora, a volta Contas e o bloco da chave. A chave SHALL NOT aparecer.

#### Scenario: Página da conta

- **WHEN** a pessoa abre Detalhes
- **THEN** a página mostra o consumo ou a frase de que não leu
- **THEN** o link é azul, abre cursor.com/dashboard e traz o ícone de abrir fora
- **THEN** a volta é o texto Contas e a chave não aparece

#### Scenario: Bloco da chave

- **WHEN** a pessoa está em Detalhes
- **THEN** a página mostra o consumo ou «Não leu o consumo.» e o link azul
- **THEN** o bloco da chave tem Trocar e Apagar e a chave não aparece

### Requirement: Lista de skills

Skills SHALL listar editor, plugin, agente e a pasta da pessoa. A pasta da pessoa SHALL começar vazia. Adicionar skill SHALL criar nessa pasta. Desligar SHALL NOT apagar o arquivo.

#### Scenario: Quatro origens

- **WHEN** a pessoa abre Skills
- **THEN** a lista separa editor, plugin, agente e a pasta da pessoa
- **THEN** Adicionar skill cria na pasta da pessoa e Desligar não apaga o arquivo

#### Scenario: Pasta da pessoa

- **WHEN** a pessoa abre Skills
- **THEN** editor, plugin, agente e a pasta da pessoa aparecem separados
- **THEN** a pasta da pessoa começa vazia

### Requirement: Várias contas de repositório

A mesma conta do Cursor SHALL ligar várias contas do GitHub e várias do GitLab. Conectar SHALL conferir o token no serviço, e a linha SHALL mostrar o usuário do serviço. Cada conexão SHALL ter o próprio Desconectar. Conectar outra conta do mesmo serviço SHALL NOT apagar a anterior. O mesmo usuário conectado de novo SHALL trocar só o token dele. O token SHALL NOT aparecer na tela, no log nem no celular, e `repositorios.json` SHALL ficar em modo `0600`. Sair da conta do Cursor SHALL tirar as conexões dela da lista e da run, e Apagar SHALL removê-las do disco. Cada conexão SHALL listar os repositórios daquele usuário com o próprio token. A lista SHALL seguir o estilo das linhas `.account` do desenho, com uma linha por conexão.

#### Scenario: Duas contas do GitHub

- **WHEN** a pessoa conecta um GitHub pessoal e depois um GitHub da empresa na mesma conta do Cursor
- **THEN** as duas conexões aparecem, cada uma com o usuário e o próprio Desconectar
- **THEN** o token não aparece na tela nem no log, e `repositorios.json` fica em `0600`

#### Scenario: Desconectar uma

- **WHEN** a pessoa desconecta uma das conexões do mesmo serviço
- **THEN** só essa sai e a outra continua

#### Scenario: Token recusado

- **WHEN** o serviço recusa o token
- **THEN** a conexão não entra e a aba diz que o token não foi aceito

#### Scenario: Sair e Apagar

- **WHEN** a pessoa sai da conta do Cursor
- **THEN** as conexões dessa conta deixam a lista e a run
- **WHEN** a pessoa apaga a conta
- **THEN** as conexões dessa conta saem de `repositorios.json`

#### Scenario: Repositórios da conexão

- **WHEN** a pessoa abre os repositórios de uma conexão
- **THEN** a aba lista os repositórios daquele usuário, lidos com o token dessa conexão

### Requirement: Pesquisar e remover em MCP e plugins

A aba MCP e plugins SHALL pesquisar os servidores e os plugins pelo nome. Adicionar plugin do marketplace SHALL pesquisar o catálogo. Remover SHALL ser diferente de Desligar: remover o servidor SHALL apagar o registro e o segredo dele; remover o plugin SHALL apagar a cópia baixada e os servidores que ele trouxe, e a pasta desta máquina SHALL continuar no disco.

#### Scenario: Pesquisar

- **WHEN** a pessoa escreve na pesquisa de servidores ou de plugins
- **THEN** a lista mostra só os nomes que contêm o texto

#### Scenario: Remover servidor

- **WHEN** a pessoa remove um servidor
- **THEN** ele sai da lista e de `mcp.json`, com o segredo
- **THEN** Desligar, ao contrário, deixa o servidor na lista

#### Scenario: Remover plugin

- **WHEN** a pessoa remove um plugin
- **THEN** ele sai da lista, a cópia baixada sai do disco e os servidores dele saem do MCP
- **THEN** um plugin desta máquina deixa a pasta no lugar

### Requirement: Servidores e plugins como no Cursor

Adicionar servidor SHALL aceitar este computador, com comando e variáveis, ou endereço, com URL e cabeçalho. A linha SHALL mostrar o estado e o número de ferramentas lidos do próprio servidor. O servidor que pede login SHALL mostrar Entrar, e Entrar SHALL fazer o login no perfil do navegador da conta em uso. Ligar e Desligar SHALL valer para o próximo envio. Adicionar plugin SHALL aceitar o marketplace do Cursor, um repositório git ou uma pasta desta máquina, e o plugin SHALL trazer os servidores MCP e as skills dele. A run SHALL chamar só os servidores ligados da conta em uso. O comando, o endereço e o segredo SHALL NOT aparecer na tela, no log nem no celular.

#### Scenario: Servidor deste computador

- **WHEN** a pessoa adiciona um servidor com comando
- **THEN** a linha mostra o estado e o número de ferramentas que o servidor listou
- **THEN** o comando e as variáveis não aparecem na tela

#### Scenario: Servidor que pede login

- **WHEN** o endereço responde que precisa de login
- **THEN** a linha mostra precisa entrar e o botão Entrar
- **WHEN** a pessoa entra e o serviço devolve o acesso
- **THEN** o servidor fica conectado e o acesso fica em `mcp.json` em `0600`

#### Scenario: Plugin do marketplace

- **WHEN** a pessoa pesquisa o marketplace e adiciona um plugin
- **THEN** o plugin aparece na lista com a origem Marketplace
- **THEN** as skills e os servidores dele aparecem em Skills e em MCP

#### Scenario: A run chama os ligados da conta

- **WHEN** a conta em uso tem um servidor ligado e outro desligado, e outra conta tem um servidor ligado
- **THEN** a run recebe só o ligado da conta em uso
- **THEN** o comando, o endereço e o segredo não aparecem no fio, no log nem na resposta do celular

### Requirement: Skills ligadas na run do chat

A run do chat SHALL receber as skills ligadas do editor, dos plugins, do agente e da pasta da pessoa. O interruptor SHALL ser lido de `skills.json` a cada envio. A skill desligada SHALL ficar fora da run e o arquivo SHALL continuar. A skill criada por Adicionar skill SHALL entrar na run. A lista SHALL NOT ser colada no prompt.

#### Scenario: Skill ligada e desligada

- **WHEN** uma skill está ligada e outra desligada, e a pessoa envia no chat
- **THEN** a run recebe a ligada e não recebe a desligada
- **THEN** o prompt enviado não traz a lista

#### Scenario: Skill da pasta da pessoa

- **WHEN** a pessoa cria uma skill por Adicionar skill
- **THEN** a run seguinte recebe essa skill

### Requirement: Fio do chat como o Cursor

O fio SHALL mostrar com a formatação certa tudo o que a run entrega. O markdown SHALL cobrir parágrafo, títulos, lista com hífen, lista numerada, lista aninhada, lista de tarefas, tabela, bloco de código, negrito, itálico, tachado, código em linha, link, citação em bloco, linha horizontal e citação arquivo:linha. A imagem gerada SHALL aparecer no fio. A pergunta com alternativas SHALL segurar a run até a escolha, Outro, Pular ou Continuar, e depois SHALL mostrar a resposta. O plano SHALL mostrar o estado de cada tarefa e a contagem pelo estado, e Construir SHALL passar a conversa para Agente e executar o plano. O pensamento SHALL abrir e fechar. Cada linha de ferramenta SHALL ter o verbo da ferramenta, o diff +/− quando houver e a falha em vermelho. Com a run em curso, o fio SHALL atualizar sozinho com Trabalhando, o passo atual e o texto chegando, e Parar SHALL cancelar. Copiar SHALL copiar o bloco, e a citação arquivo:linha SHALL abrir o arquivo da pasta escolhida naquela linha.

#### Scenario: Markdown

- **WHEN** a resposta traz títulos, listas numeradas e aninhadas, lista de tarefas, itálico, tachado, link, citação em bloco e linha horizontal
- **THEN** cada um aparece com a formatação dele

#### Scenario: Imagem

- **WHEN** a run gera uma imagem
- **THEN** o fio mostra a imagem, não só a frase

#### Scenario: Pergunta

- **WHEN** a run faz uma pergunta com alternativas
- **THEN** a run espera e o fio mostra as alternativas, Outro, Pular e Continuar
- **WHEN** a pessoa escolhe e continua, ou pula
- **THEN** a run recebe a resposta e segue, e a pergunta mostra a resposta

#### Scenario: Plano

- **WHEN** a run entrega um plano e atualiza as tarefas
- **THEN** cada tarefa aparece com o estado dela e a contagem soma só as concluídas
- **WHEN** a pessoa clica Construir
- **THEN** a conversa passa para Agente e a run executa o plano

#### Scenario: Pensamento e ferramentas

- **WHEN** o fio tem pensamento e linhas de ferramenta
- **THEN** o pensamento abre e fecha e continua aberto quando o fio atualiza
- **THEN** cada linha tem o verbo da ferramenta, o diff +/− quando houver, e a falha fica em vermelho

#### Scenario: Run em curso

- **WHEN** a run está em curso
- **THEN** o fio atualiza sozinho com Trabalhando, o passo atual e o texto chegando
- **WHEN** a pessoa clica Parar
- **THEN** a run é cancelada

#### Scenario: Copiar e citação

- **WHEN** a pessoa clica Copiar num bloco de código
- **THEN** o texto do bloco vai para a área de transferência
- **WHEN** a pessoa clica numa citação arquivo:linha
- **THEN** o arquivo da pasta escolhida abre naquela linha
