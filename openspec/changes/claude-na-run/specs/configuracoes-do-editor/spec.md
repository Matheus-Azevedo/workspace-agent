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

Detalhes de uma conta Claude SHALL mostrar inicial, nome, provedor, «Chave gravada», Trocar, Apagar e Sair. SHALL dizer «O consumo desta conta fica no Console da Anthropic.» e trazer o link `https://platform.claude.com/` com o ícone de abrir fora, sem botão cheio. SHALL NOT mostrar plano, percentagens, renovação nem gasto. SHALL NOT ler o consumo no Cursor.

#### Scenario: Detalhes

- **WHEN** a pessoa abre Detalhes da conta Claude
- **THEN** vê a frase do Console da Anthropic e o link
- **THEN** não vê plano, percentagem nem renovação
- **THEN** o valor da chave não está na tela

### Requirement: MCP com conta Claude

Com uma conta Claude em uso, a aba MCP e plugins SHALL dizer «Os servidores desta aba entram só na run do Cursor.». A run Claude SHALL NOT chamar esses servidores nesta change.

#### Scenario: Aba MCP

- **WHEN** a conta em uso é Claude e a pessoa abre MCP e plugins
- **THEN** a aba mostra a frase
- **THEN** a run Claude abre sem esses servidores
