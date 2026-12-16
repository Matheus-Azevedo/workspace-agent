## ADDED Requirements

### Requirement: Conversa Claude no mesmo chat

A conversa de um espaço Claude SHALL usar a mesma metade do chat: abas, histórico, modos, fio, Parar, cópia e citação. A janela SHALL NOT abrir outro painel de agente nem ganhar ícone na faixa. Toda conversa de um espaço SHALL ser do provedor do espaço e SHALL NOT mudar de provedor.

#### Scenario: Espaço Claude

- **WHEN** a pessoa abre a janela de um espaço Claude e envia um prompt
- **THEN** o chat mostra a conversa nas mesmas abas e no mesmo histórico
- **THEN** o id do agente começa com `claude-`
- **THEN** a faixa tem os mesmos ícones de um espaço Cursor

#### Scenario: Dois espaços nos mesmos diretórios

- **WHEN** o espaço Cursor Loja e o espaço Claude Loja Claude têm o mesmo diretório e os dois estão abertos
- **THEN** cada janela mostra só as conversas do seu espaço
- **THEN** as conversas de Loja continuam no Cursor e as de Loja Claude no Claude

### Requirement: Modelos do espaço Claude

Num espaço Claude, o seletor de modelos SHALL listar Padrão e os modelos que a Anthropic devolve para a chave da conta do espaço, com o rótulo «Claude Agent» no topo da lista. Padrão SHALL abrir a run sem modelo nomeado. A escolha SHALL ficar em `model.json` do espaço, na chave `claude`, e uma escolha do Cursor no mesmo arquivo SHALL NOT valer na run Claude. O seletor SHALL NOT mostrar parâmetros nesta change. Sem a lista, o seletor SHALL dizer que a lista de modelos não veio e Padrão SHALL continuar.

#### Scenario: Lista Claude

- **WHEN** o espaço é Claude e a pessoa abre o seletor
- **THEN** vê «Claude Agent», Padrão e os modelos da Anthropic
- **THEN** não vê Auto, Composer nem os modelos do Cursor

#### Scenario: Escolha do Cursor copiada

- **WHEN** o `model.json` do espaço Claude tem no topo uma escolha do Cursor e não tem `claude`
- **THEN** o seletor mostra Padrão
- **THEN** a run Claude abre sem modelo nomeado

### Requirement: Limite do Cursor fora do espaço Claude

Num espaço Claude, o chat SHALL NOT mostrar o aviso de limite do período, SHALL NOT trocar para o Composer e SHALL NOT bloquear a run por esse período. Context Usage SHALL NOT mostrar número inventado para a conversa Claude.

#### Scenario: Sem aviso de limite

- **WHEN** o espaço é Claude e uma conta Cursor desta máquina tem o período esgotado
- **THEN** a run Claude abre
- **THEN** o aviso de limite não aparece

#### Scenario: Escolher modelo sem limite

- **WHEN** o espaço é Claude e a pessoa escolhe um modelo Claude
- **THEN** a escolha não passa pelo limite do período nem vira Composer
