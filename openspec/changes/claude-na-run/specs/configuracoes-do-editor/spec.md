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

Detalhes de uma conta Claude SHALL mostrar inicial, nome, provedor, «Chave gravada», Trocar, Apagar e Sair, e SHALL NOT mostrar Relogar. SHALL dizer «O consumo desta conta fica no Console da Anthropic.» e trazer o link `https://platform.claude.com/` com o ícone de abrir fora, sem botão cheio. SHALL NOT mostrar plano, percentagens, renovação nem gasto. SHALL NOT ler o consumo no Cursor.

#### Scenario: Detalhes

- **WHEN** a pessoa abre Detalhes da conta Claude
- **THEN** vê a frase do Console da Anthropic e o link
- **THEN** não vê plano, percentagem nem renovação
- **THEN** não vê Relogar
- **THEN** o valor da chave não está na tela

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
