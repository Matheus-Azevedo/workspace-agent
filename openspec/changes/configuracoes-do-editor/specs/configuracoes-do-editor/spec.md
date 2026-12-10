## ADDED Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` à risca. Ordem, cópia, cores e o que cada clique abre SHALL ser os desse arquivo. Dado fictício do desenho SHALL NOT virar nome fixo de produto.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML
- **THEN** a tela construída fica igual ao HTML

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

A aba Conta SHALL guardar mais de uma conta do Cursor ao mesmo tempo. O clique numa conta SHALL trocar a conta em uso e SHALL NOT sair da outra. Cada conta SHALL ter Detalhes. Detalhes SHALL abrir a página dessa conta. A volta SHALL ser o texto Contas com a seta, sem botão cheio. A página SHALL ter inicial, nome, e-mail, plano, o consumo do período dessa conta, a renovação, o link Abrir a conta no Cursor e Sair, e a chave dessa conta, com Trocar e Apagar. O consumo SHALL ser o período da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O gasto de um agente SHALL NOT ocupar o lugar desse período. O editor SHALL NOT inventar esse número. Sem o sinal de limite desse período, a troca para o Composer SHALL NOT acontecer. Se a leitura falhar, a página SHALL dizer que não leu o consumo e o link SHALL permanecer. O link SHALL abrir `https://cursor.com/dashboard`, SHALL trazer o ícone de abrir fora e SHALL NOT ser um botão cheio. Sair SHALL tirar só essa conta. A chave SHALL NOT aparecer. Adicionar conta SHALL incluir outra sem sair das que já estão.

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
