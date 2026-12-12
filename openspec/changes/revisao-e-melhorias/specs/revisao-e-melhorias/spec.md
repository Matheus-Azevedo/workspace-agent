## ADDED Requirements

### Requirement: Worktree do Cursor

A Worktree da faixa SHALL ser a worktree do Cursor na pasta escolhida. O painel SHALL criar um checkout git isolado. A pasta principal SHALL permanecer intocada até a pessoa trazer o resultado. No chat do editor, `/worktree` SHALL continuar a conversa nesse checkout, `/apply-worktree` SHALL trazer as alterações para a pasta principal, `/delete-worktree` SHALL remover o checkout e `/best-of-n` SHALL dar um checkout a cada modelo. A preparação SHALL ler `.cursor/worktrees.json`, nas chaves `setup-worktree`, `setup-worktree-unix` e `setup-worktree-windows`. Trocar a pasta em Configurações SHALL mostrar só as worktrees dessa pasta. As duas linhas do desenho SHALL ser fictícias e SHALL NOT ser o painel. Uma lista de dois nomes SHALL NOT cumprir o painel. A Agents Window do Cursor SHALL NOT entrar.

#### Scenario: Checkout isolado

- **WHEN** a pessoa abre Worktree na pasta escolhida
- **THEN** o painel cria um checkout git isolado dessa pasta
- **THEN** a pasta principal permanece intocada até `/apply-worktree`

#### Scenario: Comandos no chat

- **WHEN** a pessoa usa o chat do editor
- **THEN** `/worktree` continua a conversa nesse checkout
- **THEN** `/apply-worktree` traz as alterações para a pasta principal
- **THEN** `/delete-worktree` remove o checkout
- **THEN** `/best-of-n` dá um checkout a cada modelo

#### Scenario: Preparação da worktree

- **WHEN** o checkout é preparado
- **THEN** a preparação lê `.cursor/worktrees.json` nas chaves `setup-worktree`, `setup-worktree-unix` e `setup-worktree-windows`

#### Scenario: Troca de pasta

- **WHEN** a pessoa troca a pasta em Configurações
- **THEN** Worktree mostra só as worktrees dessa pasta

#### Scenario: Linhas fictícias

- **WHEN** a maquete mostra duas linhas de worktree
- **THEN** esses nomes não são o painel
- **THEN** uma lista de dois nomes não cumpre a worktree do Cursor

### Requirement: Largura da listagem de Arquivos

A aba lateral de Arquivos SHALL guardar a largura que a pessoa escolheu ao arrastar a borda. Trocar de painel e voltar, recolher e abrir a listagem, e fechar e reabrir a janela SHALL NOT devolver essa aba à largura inicial. Recolher SHALL NOT descartar a largura guardada. Ao abrir de novo, a aba SHALL aparecer no tamanho que a pessoa escolheu.

#### Scenario: Troca de painel

- **WHEN** a pessoa arrasta a borda da aba de Arquivos, abre outro painel da faixa e volta a Arquivos
- **THEN** a aba abre na largura que a pessoa deixou

#### Scenario: Recolher e abrir

- **WHEN** a pessoa recolhe a listagem e a abre de novo
- **THEN** a aba abre na largura guardada

#### Scenario: Fechar e reabrir a janela

- **WHEN** a pessoa fecha a janela e a abre de novo
- **THEN** a aba de Arquivos abre na mesma largura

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

A listagem SHALL mostrar a árvore da pasta com o tema de ícone. A barra do editor SHALL ter o recolhimento da listagem antes de Open Changes.

#### Scenario: Árvore

- **WHEN** a pessoa abre Arquivos numa pasta
- **THEN** a árvore mostra os arquivos com o tema de ícone
- **THEN** a barra do editor tem o recolhimento antes de Open Changes

#### Scenario: Pasta escolhida

- **WHEN** a pessoa abre Arquivos com a pasta escolhida
- **THEN** a listagem mostra a árvore dessa pasta
- **THEN** a barra do editor tem o recolhimento antes de Open Changes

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
