# claude-extensao

## Purpose

Usar o plano do Claude (claude.ai) num espaço próprio, `claude-extension`, pela extensão oficial `Anthropic.claude-code`: a conta é uma pasta de configuração, o chat é a aba da extensão travada na metade direita e o celular só lista e lê as sessões.

## Requirements

### Requirement: Conta da extensão do Claude

Adicionar conta, em Contas e em Novo espaço, SHALL oferecer o método «Extensão do Claude» ao lado do Cursor. A conta de extensão SHALL pedir o nome e, enquanto não houver conta padrão, a escolha entre «Conta padrão da máquina» (`~/.claude`) e «Nova conta» (pasta própria). SHALL ser gravada em `accounts.json` com `provider` `claude-extension` e `configDir` (`default` ou `contas-claude/<id>`), sem `key`, `email` nem `adminKey`, sem chamada à Anthropic. A máquina SHALL aceitar várias contas de extensão e no máximo uma conta padrão. A pasta de uma conta não padrão SHALL ser criada vazia, `0700`, em `contas-claude/<id>/` na raiz de dados compartilhada, fora de `espacos/<id>/`. O formulário SHALL NOT pedir chave, e-mail, senha nem login.

#### Scenario: Conta de extensão no Novo espaço

- **WHEN** a pessoa, em Novo espaço, adiciona a conta «Plano» com o método Extensão do Claude e a opção Nova conta
- **THEN** `accounts.json` tem a conta «Plano» com `provider` `claude-extension`, `configDir` `contas-claude/<id>` e sem `key`
- **THEN** nenhum pedido sai para a Anthropic

#### Scenario: Pasta da conta sob a raiz de dados

- **WHEN** a conta «Plano» é criada com pasta própria
- **THEN** existe a pasta vazia `contas-claude/<id>/`, com modo `0700`, ao lado de `accounts.json`
- **THEN** nada é criado em `espacos/`

#### Scenario: Conta padrão

- **WHEN** a pessoa adiciona a conta «Pessoal» com a opção Conta padrão da máquina
- **THEN** a conta tem `configDir` `default`
- **THEN** nenhuma pasta é criada e nada sob `~/.claude` é alterado

#### Scenario: Só uma conta padrão

- **WHEN** já há uma conta padrão e a pessoa adiciona outra conta de extensão
- **THEN** o formulário não oferece Conta padrão da máquina e a nova conta tem pasta própria

#### Scenario: Dois métodos de conta

- **WHEN** a pessoa abre Adicionar conta
- **THEN** os métodos são Extensão do Claude e Cursor

### Requirement: Espaço com extensão

Criar espaço com uma conta de extensão SHALL gravar `provider` `claude-extension` e a conta em `espaco.json`, e esses valores SHALL NOT mudar. O espaço com conta de extensão SHALL contar como espaço com conta, embora a conta não tenha chave. Vários espaços SHALL poder usar a mesma conta de extensão. Escolher conta, num espaço `claude-extension` sem conta, SHALL listar só as contas de extensão.

#### Scenario: Espaço nasce com a extensão

- **WHEN** a pessoa cria o espaço Plano com a conta de extensão «Plano»
- **THEN** `espacos/plano/espaco.json` tem `provider` `claude-extension` e a conta «Plano»
- **THEN** o Início mostra o espaço com conta e com Abrir

#### Scenario: Duas contas de extensão em espaços diferentes

- **WHEN** o espaço Acme usa a conta «Empresa» e o espaço Pessoal usa a conta padrão, e os dois estão abertos
- **THEN** a janela de Acme abre com `CLAUDE_CONFIG_DIR` na pasta de «Empresa»
- **THEN** a janela de Pessoal abre sem `CLAUDE_CONFIG_DIR`

#### Scenario: Mesma conta em dois espaços

- **WHEN** os espaços Acme e Orion usam a conta «Empresa»
- **THEN** as duas janelas abrem com `CLAUDE_CONFIG_DIR` na mesma pasta `contas-claude/<id>/`

#### Scenario: Escolher conta do mesmo método

- **WHEN** a conta de extensão do espaço Plano foi apagada, e existem uma conta de extensão «Empresa», uma conta `claude` legada e uma conta Cursor
- **THEN** Escolher conta do espaço Plano lista só «Empresa»

### Requirement: Instalação automática da extensão

O app SHALL instalar a extensão `Anthropic.claude-code` na última versão estável do Open VSX, no pacote da plataforma desta máquina, em `espacos/<id>/editor/extensions`, ao criar o espaço com extensão e ao subir o runtime dele quando ela faltar. O download SHALL vir só de `open-vsx.org` e SHALL ser recusado se a ficha não for verificada, for pré-lançamento ou não for da plataforma e do nome pedidos. O código SHALL NOT fixar versão da extensão. A falta de rede SHALL NOT impedir o espaço de nascer nem a janela de abrir. Logs SHALL registrar a versão instalada numa frase fixa, sem caminho nem conteúdo.

#### Scenario: Instala ao criar

- **WHEN** a pessoa cria um espaço com extensão numa máquina `x86_64` com rede
- **THEN** o pedido ao Open VSX é por `Anthropic/claude-code/linux-x64/latest`
- **THEN** a extensão fica em `espacos/<id>/editor/extensions`
- **THEN** Logs registra «Extensão do Claude na versão <versão>.»

#### Scenario: Sem rede

- **WHEN** o Open VSX não responde ao criar o espaço
- **THEN** o espaço é gravado
- **THEN** a janela abre e o grupo da metade direita mostra «A extensão do Claude não foi instalada.» com Tentar de novo
- **THEN** Logs registra a falha sem a URL de download

#### Scenario: Pacote de outra plataforma

- **WHEN** a ficha devolvida pelo Open VSX tem `targetPlatform` diferente do pedido
- **THEN** nada é extraído e a instalação é recusada

#### Scenario: Pré-lançamento recusado

- **WHEN** a ficha devolvida tem `preRelease` verdadeiro
- **THEN** essa versão não é instalada

#### Scenario: Instala ao subir quando falta

- **WHEN** o runtime de um espaço com extensão sobe e a pasta da extensão não existe
- **THEN** o runtime instala a última versão estável

### Requirement: Atualização da extensão

O runtime do espaço com extensão SHALL conferir a última versão estável do Open VSX ao subir e a cada 24 h, e SHALL instalar a mais nova quando houver, mantendo a anterior até a nova estar extraída por inteiro. A versão nova SHALL valer quando a janela reabrir ou recarregar. Falha de rede ou de pacote na atualização SHALL manter a versão instalada.

#### Scenario: Versão nova disponível

- **WHEN** a extensão instalada é mais antiga que a `latest` estável do Open VSX e o runtime sobe
- **THEN** a versão nova fica em `espacos/<id>/editor/extensions`
- **THEN** Logs registra a versão nova na frase fixa

#### Scenario: Falha de rede ao atualizar

- **WHEN** o Open VSX não responde na conferência de atualização
- **THEN** a versão instalada continua e a janela abre com ela

#### Scenario: Atualização com a janela aberta

- **WHEN** uma versão nova é instalada com a janela do espaço aberta
- **THEN** as abas do Claude abertas continuam na versão carregada até a janela reabrir

### Requirement: A extensão como aba travada na metade direita

Na janela de um espaço com extensão, o chat do workspace SHALL NOT aparecer, e a extensão SHALL abrir como aba do editor num grupo de editor travado (o grupo Claude) que ocupa a metade direita, no lugar do chat, com a faixa de abas visível. O grupo Claude SHALL conter só abas da extensão. Fechar a última aba do Claude SHALL reabrir uma conversa no grupo Claude. Uma aba do Claude movida para outro grupo SHALL voltar ao grupo Claude, e o grupo Claude fechado ou fundido SHALL ser recriado à direita e travado. Nova conversa SHALL abrir nova aba no grupo Claude. Arquivos abertos pela pessoa SHALL ir para o Visualizador, na metade esquerda, e SHALL NOT ficar no grupo Claude. Os comandos da faixa SHALL trocar só a metade esquerda. O `settings.json` do espaço SHALL gravar `claudeCode.preferredLocation` `panel`, `claudeCode.lockEditorGroups` `true` e `workbench.editor.dragToOpenWindow` `false`. Nesse espaço SHALL NOT existir `conversations.json`, modos Agente e Plano, seletor de modelo, Worktree do chat nem run do workspace. Os espaços Cursor e Claude com chave SHALL continuar com o chat do workspace na barra auxiliar.

#### Scenario: Abre na metade direita como aba

- **WHEN** a pessoa abre um espaço com extensão
- **THEN** a vista `workspaceAgent.chat` não aparece e a barra auxiliar está escondida
- **THEN** a metade direita é um grupo de editor travado com uma aba `claudeVSCodePanel` e a faixa de abas visível

#### Scenario: Fechar a última aba reabre

- **WHEN** a pessoa fecha a única aba do Claude do grupo Claude
- **THEN** o grupo Claude continua na metade direita
- **THEN** uma aba do Claude é reaberta nele

#### Scenario: Mover para outro grupo é devolvido

- **WHEN** a pessoa arrasta uma aba do Claude para a metade esquerda ou usa «mover para outro grupo»
- **THEN** a aba volta ao grupo Claude
- **THEN** nenhuma janela nova do editor é aberta

#### Scenario: Grupo Claude fechado é recriado

- **WHEN** o grupo Claude é fechado ou fundido com o grupo da esquerda
- **THEN** o grupo Claude é recriado à direita, travado, com as abas do Claude

#### Scenario: Nova conversa vira aba no mesmo grupo

- **WHEN** a pessoa clica em nova conversa na extensão, com uma conversa já aberta
- **THEN** o grupo Claude tem duas abas do Claude
- **THEN** não surge outro grupo de editor

#### Scenario: Arquivo vai para o Visualizador

- **WHEN** a pessoa abre um arquivo em Arquivos com o grupo Claude em foco
- **THEN** o arquivo abre no Visualizador, na metade esquerda
- **THEN** o grupo Claude continua só com abas do Claude

#### Scenario: Atalho da faixa não mexe na direita

- **WHEN** a pessoa clica em Source Control na faixa
- **THEN** a metade esquerda mostra Source Control
- **THEN** o grupo Claude continua na metade direita, com as mesmas abas

#### Scenario: Sem conversa do workspace

- **WHEN** o runtime de um espaço com extensão encerra
- **THEN** `espacos/<id>/conversations.json` não existe

#### Scenario: Espaço Cursor intacto

- **WHEN** a pessoa abre um espaço Cursor
- **THEN** a metade direita mostra o chat do workspace na barra auxiliar

### Requirement: Sem credencial da Anthropic no workspace

O app SHALL NOT oferecer login, OAuth, chave nem assinatura da Anthropic para o espaço com extensão, e SHALL NOT ler, copiar nem gravar credencial em `~/.claude` nem nas pastas das contas. A janela do espaço com extensão SHALL abrir sem `ANTHROPIC_API_KEY` e `ANTHROPIC_AUTH_TOKEN` no ambiente; com a conta padrão, sem `CLAUDE_CONFIG_DIR`; com outra conta, com `CLAUDE_CONFIG_DIR` no caminho absoluto da pasta da conta. O app SHALL gravar `claudeCode.environmentVariables` só com `CLAUDE_CONFIG_DIR`, e só se o spike mostrar que o ambiente da janela não basta.

#### Scenario: Chave na sessão gráfica

- **WHEN** a sessão gráfica tem `ANTHROPIC_API_KEY` e a pessoa abre um espaço com extensão
- **THEN** o ambiente do Electron não tem `ANTHROPIC_API_KEY`

#### Scenario: Variável herdada na conta padrão

- **WHEN** a sessão gráfica tem `CLAUDE_CONFIG_DIR` e a pessoa abre um espaço da conta padrão
- **THEN** o ambiente do Electron não tem `CLAUDE_CONFIG_DIR`

#### Scenario: Nada escrito nas pastas das contas

- **WHEN** a pessoa cria, abre e fecha um espaço com extensão e o celular lê as conversas dele
- **THEN** nenhum arquivo sob `~/.claude` nem sob `contas-claude/<id>/` é criado, alterado ou apagado pelo app, salvo a criação da pasta vazia da conta

#### Scenario: Extensão fora da pasta da conta

- **WHEN** o espaço usa uma conta não padrão e aparecem sessões dos diretórios dele em `~/.claude/projects/` depois da subida da janela
- **THEN** Detalhes e Logs avisam «A extensão pode estar usando a pasta padrão do Claude, e não a desta conta.»
- **THEN** o conteúdo dessas sessões não é lido

### Requirement: Detalhes e Contas da conta de extensão

Detalhes, no espaço com extensão, SHALL mostrar o nome da conta, o rótulo «Extensão do Claude», a frase que diz que gasto, plano, uso da sessão (5 h) e semanal (7 dias) e e-mail ficam no painel da extensão, em «Account & Usage», «View details», e o botão «Abrir o painel do Claude», que foca o grupo Claude. SHALL NOT mostrar chave, Trocar, chave Admin, gasto estimado nem consumo do período. Contas, no Início, SHALL mostrar a mesma frase na linha da conta, com o tipo (conta padrão ou pasta própria) e Apagar. Apagar SHALL tirar só o registro e SHALL NOT apagar a pasta da conta nem o `~/.claude`, e SHALL dizer onde a pasta ficou.

#### Scenario: Detalhes com aviso

- **WHEN** a pessoa abre Detalhes num espaço com extensão
- **THEN** vê a frase sobre «Account & Usage» e o botão «Abrir o painel do Claude»
- **THEN** não vê Trocar, chave Admin nem gasto

#### Scenario: Botão abre o painel

- **WHEN** a pessoa clica em «Abrir o painel do Claude»
- **THEN** o foco vai para o grupo Claude da metade direita
- **THEN** com o grupo vazio, a janela executa `claude-vscode.editor.openLast` nele

#### Scenario: Contas sem chave

- **WHEN** a pessoa abre Contas no Início com uma conta de extensão
- **THEN** a linha mostra o rótulo e a frase, sem campo de chave e sem Trocar

#### Scenario: Apagar a conta de extensão

- **WHEN** a pessoa apaga a conta de extensão «Empresa», de pasta própria
- **THEN** a conta sai de `accounts.json` e os espaços dela ficam sem conta
- **THEN** a pasta `contas-claude/<id>/` continua no disco, com o que tinha

#### Scenario: Apagar a conta padrão

- **WHEN** a pessoa apaga a conta padrão
- **THEN** nada sob `~/.claude` é tocado

### Requirement: MCP, plugins e skills não se aplicam

No espaço com extensão, as abas MCP e plugins e Skills SHALL listar o que a conta do Claude e os diretórios do espaço têm, e SHALL NOT mostrar os servidores, plugins e skills do workspace. O espaço SHALL NOT criar `mcp.json`, `plugins/` nem `skills.json`, e `GET /comandos` SHALL responder a lista vazia na forma de hoje.

#### Scenario: Aba MCP com aviso

- **WHEN** a pessoa abre a aba MCP e plugins num espaço com extensão
- **THEN** vê o aviso de onde a lista vem e os servidores da conta e dos diretórios, com nome, alcance, tipo e alvo, e nenhum segredo

#### Scenario: Comandos vazios

- **WHEN** o celular pede `GET /comandos` do espaço com extensão
- **THEN** a resposta é `200` com a lista vazia

### Requirement: Celular lista as conversas da extensão

`GET /conversas` SHALL incluir as sessões da extensão dos diretórios do espaço com extensão, lidas de `<pasta da conta do espaço>/projects/<diretório codificado>/*.jsonl` (`~/.claude` na conta padrão, `contas-claude/<id>/` nas outras), com `agentId` `ext-<id da sessão>`, `runId` igual ao id da sessão, `folder` com o nome do espaço e `status` `finished`, na mesma forma de resposta dos outros espaços. A lista SHALL trazer no máximo as 200 sessões mais recentes do espaço. O runtime SHALL NOT ler fora das pastas que correspondem aos diretórios do espaço na pasta da conta do espaço, SHALL NOT ler a pasta de outra conta e SHALL NOT seguir link simbólico.

#### Scenario: Celular lista

- **WHEN** o espaço Plano tem duas sessões da extensão na pasta do seu diretório
- **THEN** `GET /conversas` traz duas linhas com `folder` «Plano», `status` `finished` e `agentId` começando por `ext-`

#### Scenario: Pasta de outro projeto

- **WHEN** há sessões em `<pasta da conta>/projects/` de um diretório que não é do espaço
- **THEN** elas não aparecem na lista do espaço

#### Scenario: Leitor usa a pasta certa

- **WHEN** o espaço Acme usa a conta «Empresa», e há sessões do mesmo diretório em `contas-claude/<id de Empresa>/projects/` e em `~/.claude/projects/`
- **THEN** `GET /conversas` de Acme traz só as sessões da pasta de «Empresa»

#### Scenario: Link simbólico

- **WHEN** um `.jsonl` da pasta do espaço é link simbólico
- **THEN** ele não é lido nem listado

### Requirement: Celular lê a conversa da extensão

`GET /runs/<ext-id>/<id>` SHALL devolver o fio da sessão nas linhas que o app já conhece: texto do usuário como `user`, texto do assistente como `assistant`, pensamento como `thinking` e ferramenta como `tool` só com nome e estado. Entrada e saída de ferramenta, anexos e imagens SHALL NOT entrar. A conversão SHALL ser uma função pura de registros para linhas. O leitor SHALL ler no máximo os últimos 20 MiB de cada sessão.

#### Scenario: Celular lê

- **WHEN** a sessão tem uma pergunta, uma resposta e uma ferramenta `Read` que terminou bem
- **THEN** o fio tem a linha `user`, a linha `assistant` e a linha `tool` com `name` `Read` e estado concluído

#### Scenario: Ferramenta com erro

- **WHEN** o resultado da ferramenta veio com erro
- **THEN** a linha `tool` tem o estado de erro e não traz a saída

#### Scenario: Sessão grande

- **WHEN** a sessão passa de 20 MiB
- **THEN** o fio mostra só a parte final, começando numa linha inteira

### Requirement: Sessão corrompida tolerada

O leitor SHALL ser tolerante a mudança de formato. Um campo desconhecido SHALL ser ignorado. Uma linha que não é JSON, um registro de tipo desconhecido ou de subagente SHALL ser pulado sem derrubar a conversa nem a lista. Uma sessão da qual nenhum registro é reconhecido SHALL continuar na lista, e o fio dela SHALL ser só a frase fixa «Formato de sessão não reconhecido. Abra a conversa na extensão do Claude, no computador.». Um arquivo que não abre SHALL sair da lista e ir para Logs sem o caminho completo e sem conteúdo. Nenhum desses casos SHALL derrubar a lista nem o runtime.

#### Scenario: Linha quebrada no meio

- **WHEN** a sessão tem uma linha truncada entre duas mensagens válidas
- **THEN** o fio mostra as duas mensagens válidas

#### Scenario: Tipo e campo desconhecidos

- **WHEN** a sessão tem um registro de tipo que o leitor não conhece e uma mensagem válida com um campo novo
- **THEN** o registro desconhecido não aparece e a mensagem válida aparece

#### Scenario: Atualização muda o formato

- **WHEN** uma atualização da extensão grava uma sessão em formato que o leitor não reconhece, ao lado de sessões no formato conhecido
- **THEN** `GET /conversas` responde `200` com todas as sessões
- **THEN** o fio da sessão nova é só a frase «Formato de sessão não reconhecido.»
- **THEN** as outras sessões são lidas normalmente

#### Scenario: Arquivo ilegível

- **WHEN** um `.jsonl` da pasta do espaço não pode ser aberto
- **THEN** `GET /conversas` responde `200` sem essa sessão

### Requirement: Envio recusado como somente leitura

No espaço com extensão e com «Claude pelo celular» desligado, `POST /runs` com esse espaço, `POST /runs/<agente>` e `POST /runs/<agente>/<run>/cancel` SHALL responder `409` em texto, «Este espaço é somente leitura no celular. Continue a conversa na extensão do Claude, no computador.», sem abrir run, sem escrever em disco e sem chamar SDK. As rotas e os corpos dos outros espaços SHALL continuar iguais.

#### Scenario: Chat novo recusado

- **WHEN** o celular pede `POST /runs` com o espaço Plano
- **THEN** a resposta é `409` com a frase de somente leitura

#### Scenario: Continuar recusado

- **WHEN** o celular pede `POST /runs/ext-<id>` com um prompt
- **THEN** a resposta é `409` com a frase de somente leitura
- **THEN** o prompt não vai para Logs

#### Scenario: Parar recusado

- **WHEN** o celular pede `POST /runs/ext-<id>/<id>/cancel`
- **THEN** a resposta é `409` com a frase de somente leitura

#### Scenario: Sem modelo do espaço com extensão

- **WHEN** o celular pede `GET /modelos` com um espaço Cursor e um espaço com extensão
- **THEN** a lista unida tem só os modelos do espaço Cursor

### Requirement: Sem vazamento de segredo na leitura

Todo texto do fio de uma sessão da extensão SHALL passar por uma limpeza pura que troca por `[oculto]` os segredos conhecidos do processo (chaves das contas, segredo do celular, credencial interna) e padrões de credencial (`sk-ant-`, `Bearer `, `ghp_`, `github_pat_`, `xox`, bloco PEM). O fio, Logs e o log da escuta SHALL NOT trazer token, chave nem conteúdo de ferramenta.

#### Scenario: Chave colada na mensagem

- **WHEN** uma mensagem da sessão contém um texto no formato `sk-ant-` falso
- **THEN** o fio mostra `[oculto]` no lugar

#### Scenario: Token na saída de ferramenta

- **WHEN** a saída de uma ferramenta Bash da sessão contém um token falso
- **THEN** o fio não traz o token nem a saída

### Requirement: Gerenciar MCP e plugins da conta

O app SHALL adicionar, editar e remover servidores MCP e instalar, ativar, desativar, atualizar e desinstalar plugins só pelos comandos `claude mcp` e `claude plugin`, na pasta da conta do espaço. Segredo SHALL NOT ir na linha de comando nem na resposta.

#### Scenario: Token por stdin

- **WHEN** a pessoa adiciona um servidor com variável secreta
- **THEN** o valor vai por stdin e não aparece nos argumentos nem no documento

#### Scenario: Editar que falha

- **WHEN** a pessoa edita um servidor e o comando de adicionar falha
- **THEN** o servidor anterior volta a existir

### Requirement: Skills da conta e dos repositórios

O app SHALL criar, editar e excluir skills em `skills/` da conta e em `.claude/skills/` dos diretórios do espaço, e SHALL NOT alterar skill sincronizada, de plugin ou atrás de link simbólico.

#### Scenario: Nome com caminho

- **WHEN** chega uma skill com nome `../x`
- **THEN** nada é gravado

### Requirement: Logins desta máquina

A aba Repositórios SHALL mostrar o host e o usuário de cada login de `gh` e `glab`, separados das conexões do app, com Entrar e Sair. SHALL NOT mostrar token.

#### Scenario: Sair

- **WHEN** a pessoa confirma Sair num login
- **THEN** o app roda o `auth logout` daquele host
