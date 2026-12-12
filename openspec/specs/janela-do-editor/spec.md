# janela-do-editor

## Purpose

A janela do produto é o Code-OSS. O chat fica numa metade, na mesma largura, e não sai. A outra metade troca o painel. Em Arquivos, a listagem recolhe e volta por um ícone na barra do editor, antes de Open Changes.

## Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` nos painéis, na ordem, na cópia e nas cores. Dado fictício do desenho SHALL NOT virar nome fixo de produto. A barra de título e a faixa de ícones SHALL ser as do workbench em `Remote-Agent/code-oss`. A barra SHALL ter 38 pixels. À esquerda SHALL ficar o nome `workspace-agent` e a pasta. No centro SHALL ficar o texto «Pesquisar arquivos por nome». O fork desse código SHALL ser a casca. O marketplace da Microsoft SHALL NOT entrar.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML num painel
- **THEN** o painel construído fica igual ao HTML
- **WHEN** a maquete esconde o corpo e deixa a barra de título
- **THEN** minimizar, maximizar e fechar são os controles da janela do Code-OSS

### Requirement: Barra de comandos

A barra de título SHALL ser a do workbench em `Remote-Agent/code-oss`. À esquerda SHALL ficar `workspace-agent` e a pasta aberta. No centro SHALL ficar «Pesquisar arquivos por nome». À direita SHALL ficar minimizar, maximizar e fechar. O clique e Ctrl e P SHALL pesquisar os arquivos da pasta escolhida. Ctrl, Shift e P SHALL abrir os comandos. Abrir a busca SHALL NOT mudar a altura da barra nem a posição do resto da janela. Minimizar SHALL esconder a janela inteira e SHALL deixar o processo no ar. Maximizar SHALL ocupar a tela e o controle SHALL passar a restaurar. Fechar SHALL gravar o diretório desta cópia e SHALL encerrar o processo. Abrir de novo SHALL trazer a janela com a pasta que estava aberta.

#### Scenario: Controles da janela

- **WHEN** a pessoa minimiza a janela
- **THEN** a janela do Code-OSS some por inteiro
- **THEN** o processo Python continua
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

Ao abrir, a janela SHALL mostrar o editor. O chat SHALL ocupar uma metade e SHALL permanecer, com a mesma largura da outra metade. Essa largura SHALL NOT mudar ao trocar o painel, e o chat SHALL NOT ser escondido nem maximizado por cima da outra metade. A outra metade SHALL mostrar exatamente um painel: Arquivos, Worktree, Terminal, Logs, Extensões ou Configurações. Abrir outro painel SHALL substituir o anterior. Arquivos, Terminal, Problemas, recuo, codificação, fim de linha e linguagem SHALL ser os do workbench do Code-OSS. A extensão SHALL NOT reimplementar o editor de texto, o terminal nem o git. O painel Worktree SHALL ser a worktree do Cursor na pasta escolhida: um checkout git isolado, com a pasta principal intocada até a pessoa trazer o resultado. `/worktree` SHALL continuar a conversa nesse checkout. `/apply-worktree` SHALL trazer as alterações para a pasta principal. `/delete-worktree` SHALL remover o checkout. `/best-of-n` SHALL dar um checkout a cada modelo. A preparação SHALL ler `.cursor/worktrees.json`. As duas linhas do desenho SHALL NOT ser o painel. O chat e as configurações que o workbench não tem SHALL ficar na extensão. A barra de título e a faixa de ícones SHALL ser as do workbench em `Remote-Agent/code-oss`. O fork desse código SHALL entrar nesta change.

#### Scenario: Editor de verdade

- **WHEN** a pessoa abre um arquivo na metade ao lado do chat
- **THEN** o arquivo abre no editor do Code-OSS
- **THEN** o terminal dessa metade é o terminal do workbench

#### Scenario: Troca de painel

- **WHEN** a metade ao lado do chat está em Terminal e a pessoa abre Configurações
- **THEN** o terminal sai e Configurações ocupa essa metade
- **THEN** o chat continua

#### Scenario: Worktree do Cursor

- **WHEN** a pessoa abre Worktree na pasta escolhida
- **THEN** o painel é a worktree do Cursor dessa pasta: um checkout git isolado, com a pasta principal intocada até `/apply-worktree`
- **THEN** `/worktree` continua a conversa nesse checkout, `/delete-worktree` remove o checkout e `/best-of-n` dá um checkout a cada modelo
- **THEN** a preparação lê `.cursor/worktrees.json`

#### Scenario: Listagem de Arquivos

- **WHEN** a pessoa está em Arquivos e clica o ícone da listagem na barra do editor, antes de Open Changes
- **THEN** a listagem some e o editor ocupa essa metade
- **THEN** o mesmo ícone, clicado de novo, devolve a listagem
- **THEN** o chat continua na mesma largura

### Requirement: Arranque

A janela SHALL ser o Code-OSS. O processo Python SHALL continuar o runtime. Abrir esta cópia SHALL subir os dois juntos. Fechar a janela SHALL gravar os dados no diretório desta cópia e SHALL encerrar o processo. A janela pequena do navegador SHALL NOT ser a janela do editor.

#### Scenario: Fechar encerra o processo

- **WHEN** a pessoa fecha a janela do editor
- **THEN** os arquivos do processo ficam no diretório desta cópia
- **THEN** o estado da janela fica em `editor/`
- **THEN** o processo Python encerra

### Requirement: Dados desta cópia

Esta cópia SHALL gravar os seus dados num diretório só, nesta máquina, fora do repositório que a pessoa está editando e fora do Cursor. O caminho SHALL ser `$XDG_DATA_HOME/workspace-agent` quando `XDG_DATA_HOME` estiver definido, e `~/.local/share/workspace-agent` quando não estiver.

O processo Python SHALL ser o dono dos arquivos na raiz desse diretório. `accounts.json` SHALL guardar cada conta do Cursor, a chave de cada uma e qual está em uso, e SHALL ter modo `0600`. `folders.json` SHALL guardar as pastas cadastradas e a pasta escolhida. `model.json` SHALL guardar o modelo escolhido. `phone-secret.json` SHALL guardar o segredo do celular e SHALL ter modo `0600`. `repositorios.json` SHALL guardar o token de GitHub e o de GitLab de cada conta e SHALL ter modo `0600`. `mcp.json` SHALL guardar os servidores que a run chama, a conta que entrou em cada um, o alcance, o estado e o segredo de servidor, e SHALL ter modo `0600` quando houver segredo. A run SHALL chamar só os servidores ligados da conta em uso. `skills.json` SHALL guardar quais skills estão ligadas e SHALL NOT guardar o texto da skill. `conversations.json` SHALL guardar cada conversa com o id do agente, a pasta, a conta e o fio, inclusive a aba já fechada, e SHALL NOT guardar a chave, o segredo nem o token.

O celular SHALL obter esses dados pela API do processo. O celular SHALL NOT abrir esses arquivos.

O Code-OSS desta cópia SHALL usar o subdiretório `editor/` como diretório de dados do usuário, o `--user-data-dir`. Nesse subdiretório SHALL ficar o que é só da janela: layout, zoom, tema, ícones, extensões instaladas e os editores abertos. O processo SHALL NOT copiar o arquivo aberto para um segundo registro. O arquivo aberto SHALL voltar pelo workbench.

Cada conta SHALL ter o seu perfil de navegador em `browser/<id>/`, dentro do mesmo diretório, com modo `0700`. O id SHALL ser o da conta em `accounts.json`. Esse perfil SHALL guardar o cookie e o login que ficam no navegador: Entrar de um MCP, Conectar de GitHub ou GitLab, o site que a run abre e a página da conta em cursor.com. A conta em uso SHALL usar só o perfil dela. O perfil da outra conta SHALL continuar no disco. Este perfil SHALL NOT ser o perfil do navegador do sistema e SHALL NOT ficar dentro de `editor/`. Relogar SHALL renovar a sessão nesse mesmo perfil e SHALL NOT apagá-lo. Sair SHALL tirar a conta da lista e SHALL deixar o perfil, as conversas, os servidores e os tokens no disco, no mesmo id. A mesma conta que entra de novo SHALL achar esse perfil. Apagar SHALL remover o perfil, as conversas, os servidores e os tokens dessa conta.

Este diretório SHALL NOT ser `~/.config/Cursor`, SHALL NOT ser `~/.cursor` e SHALL NOT ficar dentro da pasta editada. O chat já aberto no Cursor SHALL continuar no banco do Cursor.

#### Scenario: Diretório desta cópia

- **WHEN** a pessoa fecha a janela
- **THEN** conversas, contas, chaves, pastas, modelo, segredo do celular, tokens, MCP e o interruptor das skills estão na raiz de `~/.local/share/workspace-agent`, ou em `$XDG_DATA_HOME/workspace-agent` se essa variável existir
- **THEN** o Code-OSS gravou layout, tema, extensões e editores abertos em `editor/` dentro desse diretório
- **THEN** cada conta tem o perfil de navegador em `browser/<id>/`
- **THEN** nada foi escrito em `~/.config/Cursor` nem em `~/.cursor`

#### Scenario: Dois perfis de navegador

- **WHEN** a conta pessoal entra num site e a conta da empresa entra noutro
- **THEN** o cookie pessoal fica em `browser/` da conta pessoal
- **THEN** o cookie da empresa fica em `browser/` da conta da empresa
- **THEN** o perfil do navegador do sistema não recebe esses cookies

#### Scenario: Celular não abre o arquivo

- **WHEN** o celular lista Diretório local
- **THEN** recebe as conversas pela API do processo
- **THEN** não lê os arquivos no disco

#### Scenario: Chave só do usuário

- **WHEN** a chave da conta é gravada
- **THEN** `accounts.json` fica com modo `0600`
- **THEN** a chave não está em `conversations.json`

### Requirement: Barra de ícones

A faixa SHALL ser a activity bar do Dark+. SHALL ter 48 pixels e fundo `#333333`. SHALL oferecer, nesta ordem, Arquivos, Worktree, Terminal, Logs, Extensões e, no fim, Configurações. O ícone escolhido SHALL ficar branco com a marca do item ativo.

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
