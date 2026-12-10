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

Ao abrir, a janela SHALL mostrar o editor. O chat SHALL ocupar uma metade e SHALL permanecer. A outra metade SHALL mostrar exatamente um painel: Arquivos, Worktree, Terminal, Logs, Extensões ou Configurações. Abrir outro painel SHALL substituir o anterior. Arquivos, Terminal, Problemas, recuo, codificação, fim de linha e linguagem SHALL ser os do workbench do Code-OSS. A extensão SHALL NOT reimplementar o editor de texto, o terminal nem o git. O chat e as configurações que o workbench não tem SHALL ficar na extensão. O fork do Code-OSS SHALL entrar só se a barra de título ou a faixa de ícones não couberem no workbench.

#### Scenario: Editor de verdade

- **WHEN** a pessoa abre um arquivo na metade ao lado do chat
- **THEN** o arquivo abre no editor do Code-OSS
- **THEN** o terminal dessa metade é o terminal do workbench

#### Scenario: Troca de painel

- **WHEN** a metade ao lado do chat está em Terminal e a pessoa abre Configurações
- **THEN** o terminal sai e Configurações ocupa essa metade
- **THEN** o chat continua

### Requirement: Arranque

A janela SHALL ser o Code-OSS. O processo Python SHALL continuar o runtime. Abrir esta cópia SHALL subir os dois juntos. Fechar a janela SHALL guardar conversas, pasta, arquivo aberto e configurações e SHALL encerrar o processo. A janela pequena do navegador SHALL NOT ser a janela do editor.

#### Scenario: Fechar encerra o processo

- **WHEN** a pessoa fecha a janela do editor
- **THEN** o estado fica gravado
- **THEN** o processo Python encerra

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

### Requirement: Zoom da janela

Ctrl e + SHALL aumentar a janela em 0,1. Ctrl e - SHALL diminuir em 0,1. O tamanho SHALL ficar entre 0,5 e 2. Ctrl e 0 SHALL voltar a 1.

#### Scenario: Voltar ao tamanho

- **WHEN** a janela foi aumentada e a pessoa pressiona Ctrl e 0
- **THEN** o tamanho volta a 1
