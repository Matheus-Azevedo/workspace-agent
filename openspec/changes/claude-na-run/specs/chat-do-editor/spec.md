## ADDED Requirements

### Requirement: Conversa Claude no mesmo chat

A conversa de uma conta Claude SHALL usar a mesma metade do chat: abas, histórico, modos, fio, Parar, cópia e citação. A janela SHALL NOT abrir outro painel de agente nem ganhar ícone na faixa. `docs/design/editor.html` SHALL NOT mudar. Trocar para a conta Claude SHALL trocar as abas e o histórico pelos dessa conta, como já faz a troca de conta. A conversa SHALL ficar no provedor da conta em que nasceu.

#### Scenario: Trocar para Claude

- **WHEN** a pessoa clica na conta Claude em Configurações
- **THEN** o chat mostra as abas e o histórico dessa conta na pasta aberta
- **THEN** a faixa continua com os mesmos ícones

#### Scenario: Conversa não muda de provedor

- **WHEN** uma conversa nasceu na conta Cursor e a pessoa passa para a conta Claude
- **THEN** essa conversa não aparece nas abas da conta Claude
- **THEN** ela volta quando a conta Cursor é escolhida de novo e continua no Cursor

### Requirement: Modelos da conta Claude

Com uma conta Claude em uso, o seletor de modelos SHALL listar Padrão e os modelos que a Anthropic devolve para essa chave, com o rótulo «Claude Agent» no topo da lista. Padrão SHALL abrir a run sem modelo nomeado. A escolha SHALL ficar em `model.json`, separada da escolha do Cursor. O seletor SHALL NOT mostrar parâmetros nesta change. Sem a lista, o seletor SHALL dizer que a lista de modelos não veio e Padrão SHALL continuar.

#### Scenario: Lista Claude

- **WHEN** a conta em uso é Claude e a pessoa abre o seletor
- **THEN** vê «Claude Agent», Padrão e os modelos da Anthropic
- **THEN** não vê Auto, Composer nem os modelos do Cursor

#### Scenario: Escolha separada

- **WHEN** a pessoa escolhe um modelo Claude e depois volta para a conta Cursor
- **THEN** o seletor do Cursor mostra a escolha que já tinha

### Requirement: Limite do Cursor fora da conta Claude

Com uma conta Claude em uso, o chat SHALL NOT mostrar o aviso de limite do período, SHALL NOT trocar para o Composer e SHALL NOT bloquear a run por esse período. Context Usage SHALL NOT mostrar número inventado para a conversa Claude.

#### Scenario: Sem aviso de limite

- **WHEN** a conta em uso é Claude e a conta Cursor tem o período esgotado
- **THEN** a run Claude abre
- **THEN** o aviso de limite não aparece

#### Scenario: Escolher modelo sem limite

- **WHEN** a conta em uso é Claude e a pessoa escolhe um modelo Claude
- **THEN** a escolha não passa pelo limite do período nem vira Composer
