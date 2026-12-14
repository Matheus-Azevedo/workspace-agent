## ADDED Requirements

### Requirement: Provedor da conta

Cada conta em `accounts.json` SHALL ter o provedor `cursor` ou `claude` no campo `provider`. Conta sem o campo SHALL ser lida como `cursor`. O arquivo SHALL continuar `0600`. A cópia da chave no topo do arquivo SHALL existir só quando a conta em uso é `cursor`. Uma conta em uso por vez SHALL continuar a regra.

#### Scenario: Arquivo de hoje

- **WHEN** `accounts.json` tem uma conta sem `provider`
- **THEN** essa conta é do Cursor
- **THEN** a run e a aba Conta funcionam como antes

#### Scenario: Conta Claude em uso

- **WHEN** a conta em uso é Claude
- **THEN** o topo de `accounts.json` não tem `key`
- **THEN** a chave do Cursor em uso é lida como ausente

#### Scenario: Volta para o Cursor

- **WHEN** a pessoa clica numa conta Cursor depois de usar uma Claude
- **THEN** o topo de `accounts.json` volta a ter a chave dessa conta Cursor

### Requirement: Conta Claude na aba Conta

Adicionar conta SHALL perguntar o provedor: Cursor ou Claude. A conta Claude SHALL pedir nome e chave da API do Console da Anthropic. Antes de gravar, o processo SHALL conferir a chave na Anthropic. Chave recusada, proibida ou sem rede SHALL NOT ser gravada e a aba SHALL dizer por quê. Trocar SHALL conferir a nova chave antes de substituir a antiga. A chave SHALL NOT aparecer na aba, inteira ou em pedaço. Apagar SHALL remover a chave, as conversas, o perfil e `claude/<id>/` dessa conta. Sair SHALL deixar esses dados no disco. A conta do Cursor SHALL ser adicionada como hoje.

#### Scenario: Chave aceita

- **WHEN** a pessoa adiciona a conta Claude `pessoal` e a Anthropic aceita a chave
- **THEN** `accounts.json` tem a conta `pessoal` com `provider` `claude`
- **THEN** essa conta passa a estar em uso
- **THEN** a chave não aparece na aba

#### Scenario: Chave recusada

- **WHEN** a Anthropic responde 401 para a chave
- **THEN** nada é gravado
- **THEN** a aba diz que a chave foi recusada

#### Scenario: Sem rede

- **WHEN** a conferência não alcança a Anthropic
- **THEN** nada é gravado
- **THEN** a aba diz que não conseguiu conferir a chave

#### Scenario: Trocar com chave ruim

- **WHEN** a pessoa troca a chave de uma conta Claude e a nova é recusada
- **THEN** a chave antiga continua gravada

#### Scenario: Apagar conta Claude

- **WHEN** a pessoa apaga a conta Claude `pessoal`
- **THEN** a conta, a chave, as conversas e `claude/pessoal/` saem do disco
- **THEN** as contas do Cursor continuam

### Requirement: Detalhes da conta Claude

Detalhes de uma conta Claude SHALL mostrar inicial, nome, provedor, «Chave gravada», Trocar, Apagar e Sair, e SHALL NOT mostrar Relogar. SHALL mostrar o gasto das runs deste workspace no mês e, com chave Admin gravada, o gasto da organização no mês, cada um com o rótulo do que mede. Sem chave Admin, SHALL mostrar o link de texto «Adicionar chave Admin». SHALL dizer «O resto do consumo (créditos, teto mensal e limites) fica no Console da Anthropic.» e trazer o link `https://platform.claude.com/` com o ícone de abrir fora, sem botão cheio. SHALL NOT mostrar plano, percentagem, renovação, sessão nem semanal. SHALL NOT ler o consumo no Cursor.

#### Scenario: Detalhes sem chave Admin

- **WHEN** a pessoa abre Detalhes de uma conta Claude sem chave Admin
- **THEN** vê o gasto das runs deste workspace, a frase do Console e o link
- **THEN** vê «Adicionar chave Admin» e não vê a linha da organização
- **THEN** não vê plano, percentagem, renovação, sessão nem semanal
- **THEN** não vê Relogar
- **THEN** o valor da chave não está na tela
- **THEN** nenhum pedido sai para `api.cursor.com` nem para a Anthropic

### Requirement: Gasto das runs deste workspace

Ao fim de cada resposta da run Claude, o processo SHALL somar o custo e os tokens do `ResultMessage` em `claude-spend.json`, na raiz da cópia, por conta e por mês UTC. O arquivo SHALL NOT ter chave, segredo, prompt nem caminho. Detalhes SHALL mostrar a soma do mês corrente como «Gasto das runs deste workspace em <mês>», em dólar, com «(estimativa)», e os tokens de entrada, saída e cache. Apagar a conta SHALL tirá-la do arquivo. Sair SHALL deixá-la.

#### Scenario: Soma do mês

- **WHEN** duas runs da conta Claude `pessoal` terminam em dezembro, com US$ 0,10 e US$ 0,25
- **THEN** `claude-spend.json` tem `pessoal`, mês `2026-12`, com 0,35 e duas runs
- **THEN** Detalhes mostra «US$ 0,35 (estimativa)»

#### Scenario: Mês sem run

- **WHEN** a conta Claude não tem run no mês corrente
- **THEN** Detalhes diz «Nenhuma run Claude neste mês.»

#### Scenario: Run do Cursor

- **WHEN** uma run do Cursor termina
- **THEN** `claude-spend.json` não muda

#### Scenario: Apagar tira o gasto

- **WHEN** a pessoa apaga a conta Claude `pessoal`
- **THEN** `pessoal` sai de `claude-spend.json`

### Requirement: Chave Admin da conta Claude

A chave Admin SHALL ser opcional. Antes de gravar, o processo SHALL conferi-la na API de uso e custo da Anthropic, e SHALL gravá-la só se for aceita. Ela SHALL ficar em `accounts.json` (`0600`), na conta Claude, e SHALL NOT aparecer na aba, inteira ou em pedaço. O formulário SHALL dizer que a chave Admin vê e muda a organização inteira e que o workspace só a usa para ler o gasto. Trocar SHALL conferir a nova antes de substituir. Retirar SHALL apagar só a chave Admin. Apagar e Sair SHALL levar a chave Admin junto com a conta.

#### Scenario: Chave Admin aceita

- **WHEN** a pessoa grava uma chave Admin e a Anthropic responde 200
- **THEN** a conta Claude tem `adminKey` em `accounts.json`
- **THEN** Detalhes mostra «Chave Admin gravada», Trocar e Retirar, sem o valor

#### Scenario: Chave comum no campo Admin

- **WHEN** a Anthropic responde 401 ou 403 à chave colada no campo Admin
- **THEN** nada é gravado
- **THEN** a aba diz «Essa chave não é de administrador da organização.»

#### Scenario: Admin sem rede

- **WHEN** a conferência da chave Admin não alcança a Anthropic
- **THEN** nada é gravado
- **THEN** a aba diz que não conseguiu conferir a chave

#### Scenario: Retirar chave Admin

- **WHEN** a pessoa retira a chave Admin
- **THEN** a conta continua com a chave da run e sem `adminKey`
- **THEN** a linha da organização some de Detalhes

#### Scenario: Logs sem a chave Admin

- **WHEN** o valor da chave Admin aparece num texto que iria para Logs ou para o fio
- **THEN** o valor é escondido

### Requirement: Gasto da organização

Com chave Admin gravada, Detalhes SHALL mostrar «Gasto da organização em <mês>», lido em `GET /v1/organizations/analytics/cost` desde o início do mês UTC, em dólar, com «(antes dos créditos)» e «Atualizado até <data e hora>». A leitura SHALL rodar em segundo plano, com o estado de carregando que Detalhes já tem, e SHALL NOT repetir antes de 15 minutos para a mesma conta. Sem dado do mês, Detalhes SHALL dizer «Ainda sem dados do mês na Anthropic.». Se o relatório não estiver disponível para a organização, a leitura SHALL usar `GET /v1/organizations/cost_report`. Falha SHALL dizer «Não foi possível ler o gasto da organização.» e a resposta SHALL NOT ir para Logs.

#### Scenario: Valor lido

- **WHEN** a resposta traz `amount` `"1234"` e `data_refreshed_at`
- **THEN** Detalhes mostra «US$ 12,34 (antes dos créditos)» e a data de atualização

#### Scenario: Sem dados do mês

- **WHEN** a resposta traz `data` vazio e `data_refreshed_at` nulo
- **THEN** Detalhes diz «Ainda sem dados do mês na Anthropic.»

#### Scenario: Leitura guardada

- **WHEN** a pessoa abre Detalhes duas vezes em menos de 15 minutos
- **THEN** sai um pedido só para a Anthropic

#### Scenario: Relatório antigo

- **WHEN** a resposta diz que o relatório não está disponível para a organização
- **THEN** a leitura usa `GET /v1/organizations/cost_report` do mês

#### Scenario: Falha na leitura

- **WHEN** a Anthropic responde 500 ou a rede falha
- **THEN** Detalhes diz «Não foi possível ler o gasto da organização.»
- **THEN** Logs não traz a resposta nem a chave

### Requirement: MCP e plugins seguem a conta Claude

Com uma conta Claude em uso, a aba MCP e plugins SHALL mostrar os servidores e os plugins dessa conta e SHALL funcionar como para a conta Cursor: adicionar, ligar, desligar, remover e Entrar. Um servidor chamado `workspace` SHALL ser recusado na conta Claude, porque o nome é do servidor interno da run.

#### Scenario: Lista da conta Claude

- **WHEN** a pessoa troca da conta Cursor para a conta Claude
- **THEN** a aba mostra só os servidores e plugins da conta Claude
- **THEN** os da conta Cursor continuam em `mcp.json`

#### Scenario: Nome reservado

- **WHEN** a pessoa adiciona na conta Claude um servidor chamado `workspace`
- **THEN** nada é gravado
- **THEN** a aba diz que o nome é reservado

### Requirement: Trazer da conta

A aba MCP e plugins SHALL ter «Trazer da conta», com as outras contas de qualquer provedor. Escolher uma conta SHALL copiar para a conta em uso os servidores adicionados à mão e os plugins dela. O servidor copiado SHALL levar comando, argumentos, pasta, variáveis, endereço, transporte e cabeçalhos, exceto `Authorization`, e SHALL NOT levar `secret` nem `oauth`. O servidor e o plugin copiados SHALL chegar desligados. O servidor de endereço SHALL pedir Entrar. Nome que já existe na conta em uso SHALL NOT ser copiado. A aba SHALL dizer quantos vieram e quantos já existiam. A conta de origem SHALL NOT mudar. Logs SHALL NOT trazer variável, cabeçalho nem token.

#### Scenario: Copiar sem token

- **WHEN** a conta Cursor tem o servidor `github` por endereço com login feito e a pessoa, na conta Claude, traz da conta Cursor
- **THEN** a conta Claude tem `github` desligado, com o mesmo endereço, sem `oauth` e sem `secret`
- **THEN** o estado de `github` pede Entrar
- **THEN** a conta Cursor continua com `github` ligado e com login

#### Scenario: Nome repetido

- **WHEN** a conta em uso já tem `postgres` e a conta de origem também
- **THEN** o `postgres` da conta em uso não muda
- **THEN** a aba diz que um já existia

#### Scenario: Plugin copiado

- **WHEN** a conta de origem tem o plugin `docs` ligado
- **THEN** a conta em uso passa a ter `docs` desligado, na mesma pasta
- **THEN** os servidores de `docs` aparecem na conta em uso

### Requirement: Catálogo de plugins pelo provedor

A origem Marketplace SHALL ser o catálogo do provedor da conta em uso: `cursor/plugins` para conta Cursor e `anthropics/claude-plugins-official` para conta Claude. O rótulo SHALL dizer de qual catálogo é. Do catálogo Claude, o workspace SHALL instalar as fontes caminho relativo, `github`, `url` com `https://` e `git-subdir`, só com `git`, e SHALL NOT executar nada do plugin na instalação. As fontes `npm`, `archive` e `command` SHALL NOT ser instaladas e a linha SHALL dizer isso. A cópia do catálogo Claude SHALL ficar em `plugins/claude/<nome>/`. Do plugin, a run SHALL receber só os servidores MCP e as skills.

#### Scenario: Catálogo Claude

- **WHEN** a conta em uso é Claude e a pessoa busca no Marketplace
- **THEN** a lista vem de `anthropics/claude-plugins-official`

#### Scenario: Fonte github

- **WHEN** a pessoa instala do catálogo Claude um plugin com `source` `github`
- **THEN** o workspace clona o repositório em `plugins/claude/<nome>/`
- **THEN** o plugin aparece com as skills e os servidores dele

#### Scenario: Fonte recusada

- **WHEN** o plugin do catálogo Claude tem `source` `npm`
- **THEN** nada é instalado
- **THEN** a linha diz que essa fonte não é aceita aqui

### Requirement: Skills pelo provedor

A aba Skills SHALL mostrar e a run SHALL receber os grupos pelo provedor da conta em uso. Conta Cursor: Cursor, Plugin, Agente e Suas. Conta Claude: Claude (`~/.claude/skills`), Plugin, Agente e Suas. O grupo Cursor SHALL NOT entrar na run Claude. O grupo Claude SHALL NOT entrar na run do Cursor. O interruptor de cada skill SHALL continuar em `skills.json`, pelo nome.

#### Scenario: Conta Claude

- **WHEN** a conta em uso é Claude e a pessoa abre Skills
- **THEN** vê os grupos Claude, Plugin, Agente e Suas
- **THEN** não vê o grupo Cursor

#### Scenario: Conta Cursor

- **WHEN** a conta em uso é Cursor
- **THEN** vê os grupos Cursor, Plugin, Agente e Suas, como hoje

### Requirement: Interruptor das regras do Cursor

Com uma conta Claude em uso, a aba Skills SHALL ter o interruptor «Regras do Cursor na run Claude», ligado por padrão. Desligado SHALL ser gravado em `skills.json` como `"cursorRules": false`.

#### Scenario: Desligar as regras

- **WHEN** a pessoa desliga «Regras do Cursor na run Claude»
- **THEN** `skills.json` tem `"cursorRules": false`
- **THEN** a próxima run Claude abre sem as regras do Cursor
