## ADDED Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` à risca. Ordem, cópia, cores e o que cada clique abre SHALL ser os desse arquivo. Dado fictício do desenho SHALL NOT virar nome fixo de produto.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML
- **THEN** a tela construída fica igual ao HTML

### Requirement: Barra de comandos

A barra de título SHALL mostrar, à esquerda e juntos, o nome do programa e a pasta aberta. No centro SHALL ficar a busca do Cursor. À direita SHALL ficar minimizar, maximizar e fechar. O campo SHALL ter 22 pixels, raio de 6 pixels, fundo branco a 5% e a lupa com «Pesquisar arquivos por nome». O clique e Ctrl e P SHALL pesquisar os arquivos da pasta escolhida. Ctrl, Shift e P SHALL abrir os comandos. A lista SHALL descer desse campo e SHALL NOT mudar a altura da barra nem a posição do resto da janela. Minimizar SHALL esconder o corpo e a barra de status. Maximizar SHALL ocupar a página e o botão SHALL passar a restaurar. Fechar SHALL esconder a janela e SHALL manter conversas, pasta e arquivo. Abrir de novo SHALL trazer a janela.

#### Scenario: Controles da janela

- **WHEN** a pessoa minimiza a janela
- **THEN** o corpo e a barra de status somem e a barra de título fica
- **WHEN** a pessoa maximiza e depois restaura
- **THEN** a janela volta ao tamanho anterior
- **WHEN** a pessoa fecha e abre de novo
- **THEN** a janela volta com a pasta que estava aberta

#### Scenario: Abrir não empurra a janela

- **WHEN** a pessoa abre a pesquisa
- **THEN** a barra de título conserva a altura
- **THEN** o corpo da janela permanece no mesmo lugar

#### Scenario: Pesquisar arquivo

- **WHEN** a pessoa pressiona Ctrl e P
- **THEN** o campo do centro lista os arquivos da pasta escolhida

#### Scenario: Comandos

- **WHEN** a pessoa pressiona Ctrl, Shift e P
- **THEN** o campo do centro lista os comandos

### Requirement: Duas metades

Ao abrir, a janela SHALL mostrar o editor. O chat SHALL ocupar uma metade e SHALL permanecer. A outra metade SHALL mostrar exatamente um painel: Arquivos, Worktree, Terminal, Logs, Extensões ou Configurações. Abrir outro painel SHALL substituir o anterior.

#### Scenario: Troca de painel

- **WHEN** a metade ao lado do chat está em Terminal e a pessoa abre Configurações
- **THEN** o terminal sai e Configurações ocupa essa metade
- **THEN** o chat continua

### Requirement: Barra de ícones

A barra lateral SHALL ter 48 pixels e fundo `#333333`. SHALL conter só ícones, nesta ordem: Arquivos, Worktree, Terminal, Logs, Extensões e, separado no fim, Configurações. O ícone escolhido SHALL ficar branco com marca branca na borda esquerda.

#### Scenario: Extensões pelo ícone

- **WHEN** a pessoa aciona o ícone Extensões
- **THEN** a metade ao lado do chat mostra a busca e as seções Instaladas e Recomendadas
- **THEN** o chat continua

### Requirement: Cores e barra de status

A abertura SHALL usar o Dark+. O editor SHALL ser `#1E1E1E`, a árvore `#252526`, a seleção `#04395E`, a barra de título `#3C3C3C` e a barra de status `#007ACC` com 22 pixels e texto branco. A barra SHALL fazer o que a barra do Cursor e a do VS Code fazem. O ramo SHALL abrir o checkout da pasta escolhida. Erros e avisos SHALL abrir Problemas na metade ao lado do chat. Linha e coluna SHALL abrir ir para a linha. O recuo SHALL abrir alterar recuo. A codificação SHALL abrir reabrir ou salvar com codificação. O fim de linha SHALL abrir LF ou CRLF. A linguagem SHALL abrir o modo de linguagem.

#### Scenario: Checkout

- **WHEN** a pessoa aciona o ramo
- **THEN** a lista pede o checkout e marca o ramo atual dessa pasta

#### Scenario: Problemas

- **WHEN** a pessoa aciona os erros ou os avisos
- **THEN** a metade ao lado do chat mostra Problemas
- **THEN** o chat continua

#### Scenario: Ir para a linha

- **WHEN** a pessoa aciona a linha e a coluna e confirma uma linha
- **THEN** a barra passa a mostrar essa linha

#### Scenario: Arquivo marcado

- **WHEN** um arquivo da árvore está aberto
- **THEN** a linha dele usa o fundo `#04395E`

### Requirement: Repositórios

A aba Repositórios SHALL oferecer a conexão com GitHub e com GitLab. GitHub SHALL aparecer conectada, com Desconectar. GitLab SHALL aparecer sem conexão, com Conectar. A chave da plataforma SHALL NOT aparecer nessa aba.

#### Scenario: As duas conexões

- **WHEN** a pessoa abre Repositórios
- **THEN** vê GitHub conectada e GitLab sem conexão
- **THEN** a chave da plataforma não está nessa aba

### Requirement: MCP e plugins

A aba MCP e plugins SHALL listar os servidores MCP e os plugins. Um servidor SHALL mostrar o nome, o alcance e o estado. O alcance SHALL ser este computador, este projeto ou um plugin. Conectado SHALL mostrar a quantidade de ferramentas. Novo servidor MCP SHALL pedir o nome e a forma, neste computador ou por um endereço. O comando, o endereço e o segredo SHALL NOT aparecer. Um plugin SHALL mostrar a origem, marketplace, repositório ou esta máquina, e SHALL poder ligar e desligar. Adicionar plugin SHALL oferecer essas três origens.

#### Scenario: Servidores

- **WHEN** a pessoa abre MCP e plugins
- **THEN** vê um servidor conectado, um que precisa entrar e um que começa no próximo agente
- **THEN** o comando, o endereço e o segredo não estão na tela

#### Scenario: Plugins

- **WHEN** a pessoa abre MCP e plugins
- **THEN** vê um plugin ligado, vindo do marketplace, e um desligado, vindo desta máquina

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

Configurações SHALL cadastrar pastas na aba Pastas, com nome, caminho, Retirar e Escolher pasta. A pasta escolhida SHALL ser a única cujos arquivos e worktrees aparecem. A barra de título SHALL mostrar o nome dela. Arquivos SHALL NOT percorrer o disco fora das pastas cadastradas.

#### Scenario: Troca de pasta

- **WHEN** a pessoa escolhe outra pasta cadastrada
- **THEN** Arquivos passa a listar só os arquivos dessa pasta
- **THEN** Worktree passa a listar só as árvores dessa pasta

### Requirement: Conta e chave

A aba Conta SHALL guardar mais de uma conta do Cursor ao mesmo tempo. O clique numa conta SHALL trocar a conta em uso e SHALL NOT sair da outra. Cada conta SHALL ter Detalhes. Detalhes SHALL abrir a página dessa conta. A volta SHALL ser o texto Contas com a seta, sem botão cheio. A página SHALL ter inicial, nome, e-mail, plano, uso incluído, renovação, Abrir painel e Sair, e a chave dessa conta, com Trocar e Apagar. Sair SHALL tirar só essa conta. A chave SHALL NOT aparecer. Adicionar conta SHALL incluir outra sem sair das que já estão.

#### Scenario: Troca sem sair

- **WHEN** a pessoa clica numa conta que não está em uso
- **THEN** essa conta passa a estar em uso
- **THEN** a outra continua na lista

#### Scenario: Detalhes

- **WHEN** a pessoa clica em Detalhes
- **THEN** vê plano, uso incluído, renovação, Abrir painel e Sair
- **THEN** a volta é o texto Contas com a seta, sem fundo e sem borda
- **THEN** o valor da chave não está na tela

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

### Requirement: Galeria de extensões

A busca de extensões SHALL consultar o Open VSX. A metade SHALL mostrar Instaladas e Recomendadas. O marketplace da Microsoft SHALL NOT ser a galeria. As extensões já instaladas no Cursor e no VS Code SHALL NOT aparecer sozinhas. Um pacote `.vsix` já presente em `~/.cursor/extensions` ou em `~/.vscode/extensions` SHALL poder ser instalado nesta IDE. Extensão que usa API só do Cursor ou só do VS Code da Microsoft SHALL NOT rodar. Plugin de MCP, regra e skill SHALL continuar na aba MCP e plugins, separado desta galeria.

#### Scenario: Busca

- **WHEN** a pessoa busca uma extensão
- **THEN** a busca consulta o Open VSX
- **THEN** a galeria da Microsoft não é consultada

#### Scenario: Extensão da comunidade

- **WHEN** a mesma extensão da API pública existe no Cursor, no VS Code e no Open VSX
- **THEN** esta IDE instala a cópia dela a partir do Open VSX
- **WHEN** o pacote só está na pasta do Cursor ou do VS Code nesta máquina
- **THEN** a pessoa instala esse `.vsix` nesta IDE

#### Scenario: O que não entra na galeria

- **WHEN** a pessoa abre MCP e plugins
- **THEN** esse catálogo continua o de plugin, separado da extensão de editor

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

### Requirement: Chat como o Cursor

O chat SHALL usar abas, com uma conversa visível. No fim da faixa, mais SHALL ficar na frente do ícone de histórico. Mais SHALL abrir outra aba. Fechar SHALL fechar só aquela aba. O compositor SHALL ter o pedido, o modo, o modelo e o envio. O modo SHALL abrir Agente, Plan, Debug e Ask. O modelo SHALL abrir a busca, Auto e os modelos da conta, com os parâmetros do modelo marcado.

#### Scenario: Modo

- **WHEN** a pessoa aciona Agente
- **THEN** o menu mostra Agente, Plan, Debug e Ask
- **THEN** escolher um modo troca o nome do botão

#### Scenario: Modelo

- **WHEN** a pessoa aciona o modelo
- **THEN** o painel tem a busca, Auto e o modelo marcado com os parâmetros dele

### Requirement: Mensagens do chat

O chat SHALL mostrar os mesmos tipos de mensagem do Cursor. O pedido SHALL poder ter código curto. O pensamento SHALL ficar recolhido e SHALL abrir ao clique. A resposta SHALL renderizar markdown: ênfase, lista, código em linha, bloco com a linguagem e Copiar, tabela e citação de arquivo e linha. A citação SHALL abrir o arquivo. A ferramenta SHALL aparecer numa linha, com a conta de linhas quando edita, e SHALL marcar falha, chamada MCP e imagem gerada. O plano SHALL ser um cartão com o nome e Construir na mesma linha e as tarefas abaixo, com o passo feito e o passo em andamento. A imagem gerada SHALL aparecer como prévia no fio. A pergunta SHALL oferecer alternativas, Outro, Pular e Continuar. Continuar SHALL gravar a alternativa escolhida. O fio SHALL rolar dentro da metade.

#### Scenario: Markdown e plano

- **WHEN** a pessoa abre a conversa do health check
- **THEN** vê lista, tabela, bloco de código e o plano com Construir

#### Scenario: Pergunta

- **WHEN** a pessoa escolhe uma alternativa e aciona Continuar
- **THEN** a conversa mostra a alternativa escolhida

### Requirement: Dono da conversa

Cada conversa SHALL nascer com a pasta escolhida e a conta em uso. Trocar a pasta SHALL trocar as abas abertas e o histórico pelos dessa pasta. Trocar a conta SHALL trocar as abas e o histórico pelos dessa conta, dentro da pasta aberta, e SHALL NOT sair da outra conta. Uma conversa SHALL NOT mudar de pasta nem de conta. A conversa anterior SHALL voltar quando a pasta e a conta dela forem escolhidas de novo. Um chat novo SHALL nascer na pasta escolhida e na conta em uso. Sair de uma conta SHALL tirar só as conversas dela.

#### Scenario: Troca de pasta

- **WHEN** a pessoa escolhe outra pasta
- **THEN** as abas e o histórico passam a ser os dessa pasta
- **THEN** as conversas da pasta anterior continuam guardadas

#### Scenario: Troca de conta

- **WHEN** a pessoa clica numa conta que não está em uso
- **THEN** as abas e o histórico passam a ser os dessa conta na pasta aberta
- **THEN** a outra conta continua ligada

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo
- **THEN** esse chat é da pasta escolhida e da conta em uso

### Requirement: Histórico e permanência

O histórico SHALL listar as conversas salvas, inclusive aba já fechada, e SHALL reabrir o fio. Fechar a janela SHALL guardar as conversas, a pasta escolhida, o arquivo aberto e as configurações. As conversas criadas neste editor SHALL ser as que o celular lista, continua e para em Diretório local. O chat já aberto no editor do Cursor SHALL NOT entrar nessa lista.

#### Scenario: Aba fechada

- **WHEN** a pessoa escolhe no histórico uma conversa cuja aba foi fechada
- **THEN** a aba volta com o fio que já tinha

### Requirement: Zoom da janela

Ctrl e + SHALL aumentar a janela em 0,1. Ctrl e - SHALL diminuir em 0,1. O tamanho SHALL ficar entre 0,5 e 2. Ctrl e 0 SHALL voltar a 1.

#### Scenario: Voltar ao tamanho

- **WHEN** a janela foi aumentada e a pessoa pressiona Ctrl e 0
- **THEN** o tamanho volta a 1
