## ADDED Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` à risca. Ordem, cópia, cores e o que cada clique abre SHALL ser os desse arquivo. Dado fictício do desenho SHALL NOT virar nome fixo de produto.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML
- **THEN** a tela construída fica igual ao HTML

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

A abertura SHALL usar o Dark+. O editor SHALL ser `#1E1E1E`, a árvore `#252526`, a seleção `#04395E`, a barra de título `#3C3C3C` e a barra de status `#007ACC` com 22 pixels e texto branco. A barra de status SHALL mostrar ramo, erros, avisos, linha, coluna, espaços, encoding e linguagem.

#### Scenario: Arquivo marcado

- **WHEN** um arquivo da árvore está aberto
- **THEN** a linha dele usa o fundo `#04395E`

### Requirement: Pasta escolhida

Configurações SHALL cadastrar pastas na aba Pastas, com nome, caminho, Retirar e Escolher pasta. A pasta escolhida SHALL ser a única cujos arquivos e worktrees aparecem. A barra de título SHALL mostrar o nome dela. Arquivos SHALL NOT percorrer o disco fora das pastas cadastradas.

#### Scenario: Troca de pasta

- **WHEN** a pessoa escolhe outra pasta cadastrada
- **THEN** Arquivos passa a listar só os arquivos dessa pasta
- **THEN** Worktree passa a listar só as árvores dessa pasta

### Requirement: Conta e chave

A aba Conta SHALL mostrar o cartão da conta do Cursor, com inicial, nome, e-mail, plano, uso incluído e a renovação, mais Abrir painel e Sair. SHALL mostrar a chave como gravada neste computador, com Trocar e Apagar, e SHALL NOT mostrar a chave.

#### Scenario: Chave oculta

- **WHEN** a pessoa abre Conta
- **THEN** vê nome, e-mail e plano
- **THEN** o valor da chave não está na tela

### Requirement: Temas e ícones

A aba Temas SHALL oferecer os três temas desta máquina: Dark+, Cursor Dark e Cursor Light. O marcado SHALL ter contorno `#007FD4`. File Icon Theme e Product Icon Theme SHALL ser o controle desenhado, com a lista por cima. File Icon Theme SHALL começar em Material Icon Theme. Product Icon Theme SHALL começar em Default.

#### Scenario: Lista de ícones de arquivo

- **WHEN** a pessoa abre File Icon Theme
- **THEN** a lista tem None, Minimal (Cursor), Seti (Cursor), Material Icon Theme e VSCode Icons
- **THEN** Material Icon Theme está marcado

### Requirement: Chat como o Cursor

O chat SHALL usar abas, com uma conversa visível. Mais SHALL abrir outra aba. Fechar SHALL fechar só aquela aba. O compositor SHALL ter o pedido, o modo, o modelo e o envio. O modo SHALL abrir Agente, Plan, Debug e Ask. O modelo SHALL abrir a busca, Auto e os modelos da conta, com os parâmetros do modelo marcado.

#### Scenario: Modo

- **WHEN** a pessoa aciona Agente
- **THEN** o menu mostra Agente, Plan, Debug e Ask
- **THEN** escolher um modo troca o nome do botão

#### Scenario: Modelo

- **WHEN** a pessoa aciona o modelo
- **THEN** o painel tem a busca, Auto e o modelo marcado com os parâmetros dele

### Requirement: Histórico e permanência

O histórico SHALL listar as conversas salvas, inclusive aba já fechada, e SHALL reabrir o fio. Fechar a janela SHALL guardar as conversas, a pasta escolhida, o arquivo aberto e as configurações.

#### Scenario: Aba fechada

- **WHEN** a pessoa escolhe no histórico uma conversa cuja aba foi fechada
- **THEN** a aba volta com o fio que já tinha

### Requirement: Zoom da janela

Ctrl e + SHALL aumentar a janela em 0,1. Ctrl e - SHALL diminuir em 0,1. O tamanho SHALL ficar entre 0,5 e 2. Ctrl e 0 SHALL voltar a 1.

#### Scenario: Voltar ao tamanho

- **WHEN** a janela foi aumentada e a pessoa pressiona Ctrl e 0
- **THEN** o tamanho volta a 1
