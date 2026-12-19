# janela-do-editor

## Purpose

A janela do produto é o Code-OSS. O chat fica numa metade, na mesma largura, e não sai. A outra metade troca o painel inteiro. Arquivos e Source Control ocupam essa metade sem o editor ao lado. Abrir um arquivo leva ao Visualizador.

## Requirements

### Requirement: O desenho é o contrato

A IDE SHALL seguir `docs/design/editor.html` nos painéis, na ordem, na cópia e nas cores. Dado fictício do desenho SHALL NOT virar nome fixo de produto. A barra de título e a faixa de ícones SHALL ser as do workbench em `Remote-Agent/code-oss`. A barra SHALL ter 38 pixels. À esquerda SHALL ficar o nome `workspace-agent` e a pasta. No centro SHALL ficar o texto «Pesquisar arquivos por nome». O fork desse código SHALL ser a casca. O marketplace da Microsoft SHALL NOT entrar.

#### Scenario: Divergência

- **WHEN** um texto de implementação contradiz o HTML num painel
- **THEN** o painel construído fica igual ao HTML
- **WHEN** a maquete esconde o corpo e deixa a barra de título
- **THEN** minimizar, maximizar e fechar são os controles da janela do Code-OSS

### Requirement: Barra de comandos

A barra de título SHALL ser a do workbench em `Remote-Agent/code-oss`. À esquerda SHALL ficar `workspace-agent` e o nome do espaço, com a cor do espaço no fundo da barra. No centro SHALL ficar «Pesquisar arquivos por nome». À direita SHALL ficar minimizar, maximizar e fechar. O clique e Ctrl e P SHALL pesquisar os arquivos dos diretórios do espaço. Ctrl, Shift e P SHALL abrir os comandos. Abrir a busca SHALL NOT mudar a altura da barra nem a posição do resto da janela. Minimizar SHALL esconder a janela inteira e SHALL deixar o runtime do espaço no ar. Maximizar SHALL ocupar a tela e o controle SHALL passar a restaurar. Fechar SHALL gravar os dados do espaço e SHALL encerrar o runtime desse espaço, como em `espacos`. Abrir de novo SHALL trazer a janela com os diretórios do espaço.

#### Scenario: Controles da janela

- **WHEN** a pessoa minimiza a janela
- **THEN** a janela do Code-OSS some por inteiro
- **THEN** o runtime do espaço continua
- **WHEN** a pessoa maximiza e depois restaura
- **THEN** a janela volta ao tamanho anterior
- **WHEN** a pessoa fecha e abre o espaço de novo
- **THEN** a janela volta com os diretórios do espaço

#### Scenario: Abrir não empurra a janela

- **WHEN** a pessoa abre a pesquisa
- **THEN** a barra de título conserva a altura
- **THEN** o corpo da janela permanece no mesmo lugar

#### Scenario: Pesquisar arquivo

- **WHEN** a pessoa pressiona Ctrl e P num espaço com dois diretórios
- **THEN** o campo do centro lista os arquivos dos dois

#### Scenario: Comandos

- **WHEN** a pessoa pressiona Ctrl, Shift e P
- **THEN** o campo do centro lista os comandos

### Requirement: Duas metades

Ao abrir, a janela SHALL mostrar o editor. O chat SHALL ocupar uma metade e SHALL permanecer, com a mesma largura da outra metade. Essa largura SHALL NOT mudar ao trocar o painel, e o chat SHALL NOT ser escondido nem maximizado por cima da outra metade. A outra metade SHALL mostrar exatamente um painel: Arquivos, Visualizador, Source Control, Terminal, Logs, Extensões ou Configurações. Abrir outro painel SHALL substituir o anterior. Arquivos e Source Control SHALL ocupar a metade inteira, sem o editor ao lado. Abrir um arquivo SHALL levar ao Visualizador, que SHALL mostrar só os arquivos abertos, ou a marca vazia do editor quando não houver arquivo. Source Control SHALL ser a nativa do Code-OSS. A extensão SHALL NOT reimplementar o editor de texto, o terminal nem o git. A worktree do Cursor SHALL ficar no chat: `/worktree` SHALL continuar a conversa num checkout isolado, `/apply-worktree` SHALL trazer as alterações para a pasta principal, `/delete-worktree` SHALL remover o checkout e `/best-of-n` SHALL dar um checkout a cada modelo. A preparação SHALL ler `.cursor/worktrees.json`. A faixa SHALL NOT ter um ícone Worktree. O chat e as configurações que o workbench não tem SHALL ficar na extensão. A barra de título e a faixa de ícones SHALL ser as do workbench em `Remote-Agent/code-oss`. O fork desse código SHALL entrar nesta change.

#### Scenario: Editor de verdade

- **WHEN** a pessoa abre um arquivo na metade ao lado do chat
- **THEN** o arquivo abre no editor do Code-OSS
- **THEN** o terminal dessa metade é o terminal do workbench

#### Scenario: Troca de painel

- **WHEN** a metade ao lado do chat está em Terminal e a pessoa abre Configurações
- **THEN** o terminal sai e Configurações ocupa essa metade
- **THEN** o chat continua

#### Scenario: Source Control e Visualizador

- **WHEN** a pessoa abre Source Control
- **THEN** a metade mostra só o Git nativo do Code-OSS
- **WHEN** a pessoa abre um arquivo
- **THEN** essa metade passa ao Visualizador com o arquivo
- **WHEN** a pessoa manda `/worktree` no chat
- **THEN** a conversa segue num checkout fora da pasta principal, até `/apply-worktree`

#### Scenario: Listagem de Arquivos

- **WHEN** a pessoa abre Arquivos
- **THEN** a metade mostra só a árvore da pasta escolhida
- **THEN** o editor não aparece ao lado
- **THEN** o chat continua na mesma largura

### Requirement: Arranque

A janela SHALL ser o Code-OSS. O runtime Python do espaço SHALL lançá-la, com `--user-data-dir` e `--extensions-dir` em `espacos/<id>/editor` e o `<nome>.code-workspace` do espaço. Abrir um espaço SHALL subir os dois juntos. Fechar a janela SHALL gravar os dados do espaço e SHALL encerrar o runtime dele. A janela aberta sem o runtime SHALL subir o runtime do mesmo espaço, e um segundo runtime SHALL sair se o lock do espaço já estiver tomado. A janela pequena do navegador SHALL NOT ser a janela do editor.

#### Scenario: Fechar encerra o espaço

- **WHEN** a pessoa fecha a janela do editor de um espaço sem run em curso
- **THEN** os arquivos do espaço ficam em `espacos/<id>/`
- **THEN** o estado da janela fica em `espacos/<id>/editor/`
- **THEN** o runtime desse espaço encerra

#### Scenario: Janela aberta sem o runtime

- **WHEN** a janela de um espaço abre sem o runtime no ar
- **THEN** a extensão sobe o runtime desse espaço
- **THEN** não abre uma segunda janela

### Requirement: Dados desta cópia

Esta cópia SHALL gravar os seus dados num diretório só, nesta máquina, fora do repositório que a pessoa está editando e fora do Cursor. O caminho SHALL ser `$XDG_DATA_HOME/workspace-agent` quando `XDG_DATA_HOME` estiver definido, e `~/.local/share/workspace-agent` quando não estiver.

Na raiz desse diretório SHALL ficar o que é da máquina: `accounts.json`, com cada conta e a chave de cada uma, modo `0600`, gravado sob `accounts.lock`; `browser/<id da conta>/`, modo `0700`; `pessoal/`; e os arquivos do guia, `phone-secret.json` e `guia-credencial.json` em modo `0600`, `guia.json` e `guia.lock`. O Início SHALL usar `inicio/editor/` como `--user-data-dir`.

Cada espaço SHALL gravar em `espacos/<id>/`: `espaco.json` com id, nome, conta, diretórios e cor; `conversations.json` com cada conversa, o id do agente, o espaço, o `cwd` e os `dirs` em que nasceu, a conta e o fio, inclusive a aba já fechada, sem chave, segredo nem token; `mcp.json` com os servidores e os plugins do espaço, modo `0600` quando houver segredo; `plugins/`; `repositorios.json` com os tokens do espaço, modo `0600`; `skills.json` com os interruptores, sem o texto da skill; `model.json`; `modelos.json` com a lista lida da conta, sem chave; `worktrees/`; e `editor/`, o `--user-data-dir` com `extensions/`, layout, zoom, tema, ícones e os editores abertos. `runtime.json`, modo `0600`, e `espaco.lock` SHALL existir só com o runtime no ar.

O celular SHALL obter esses dados pela API do guia. O celular SHALL NOT abrir esses arquivos. O processo SHALL NOT copiar o arquivo aberto para um segundo registro. O arquivo aberto SHALL voltar pelo workbench.

Cada conta SHALL ter o seu perfil de navegador em `browser/<id>/`. Esse perfil SHALL guardar o cookie e o login que ficam no navegador: Entrar de um MCP, Conectar de GitHub ou GitLab, o site que a run abre e a página da conta em cursor.com. O espaço SHALL usar só o perfil da conta dele. Este perfil SHALL NOT ser o perfil do navegador do sistema e SHALL NOT ficar dentro de `editor/`.

Este diretório SHALL NOT ser `~/.config/Cursor`, SHALL NOT ser `~/.cursor` e SHALL NOT ficar dentro da pasta editada. O chat já aberto no Cursor SHALL continuar no banco do Cursor.

#### Scenario: Diretório desta cópia

- **WHEN** a pessoa fecha a janela de um espaço
- **THEN** conversas, MCP, plugins, tokens, modelo e o interruptor das skills desse espaço estão em `espacos/<id>/`
- **THEN** contas, chaves e o segredo do celular estão na raiz
- **THEN** o Code-OSS gravou layout, tema, extensões e editores abertos em `espacos/<id>/editor/`
- **THEN** nada foi escrito em `~/.config/Cursor` nem em `~/.cursor`

#### Scenario: Dois espaços da mesma conta

- **WHEN** dois espaços usam a mesma conta e um deles entra num site
- **THEN** o cookie fica em `browser/<id da conta>/`
- **THEN** o outro espaço encontra esse login

#### Scenario: Celular não abre o arquivo

- **WHEN** o celular lista Diretório local
- **THEN** recebe as conversas pela API do guia
- **THEN** não lê os arquivos no disco

#### Scenario: Chave só do usuário

- **WHEN** a chave da conta é gravada
- **THEN** `accounts.json` fica com modo `0600`
- **THEN** a chave não está em nenhum `conversations.json`

### Requirement: Barra de ícones

A faixa SHALL ser a activity bar do Dark+. SHALL ter 48 pixels e fundo `#333333`. SHALL oferecer, nesta ordem, Arquivos, Visualizador, Source Control, Terminal, Logs, Extensões e, no fim, Configurações. O ícone escolhido SHALL ficar branco com a marca do item ativo.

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
