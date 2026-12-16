## MODIFIED Requirements

### Requirement: Conta fixa do espaço

A janela de um espaço SHALL NOT trocar de conta nem listar as outras contas. A aba de conta SHALL ser Detalhes da conta do espaço. Um espaço sem conta SHALL oferecer, no Início, Escolher conta, e essa SHALL ser a única forma de dar conta a um espaço que já existe. `espaco.json` SHALL gravar o provedor da conta, `cursor` ou `claude`, quando o espaço nasce, e esse provedor SHALL NOT mudar. `espaco.json` sem provedor SHALL ser lido como `cursor`. Escolher conta SHALL listar só as contas do provedor do espaço.

#### Scenario: Sem troca na janela

- **WHEN** a pessoa abre a aba de conta na janela de um espaço
- **THEN** vê Detalhes da conta do espaço
- **THEN** não há lista de contas para trocar

#### Scenario: Espaço nasce com o provedor

- **WHEN** a pessoa cria o espaço Pesquisa com a conta Claude `pessoal`
- **THEN** `espacos/pesquisa/espaco.json` tem a conta `pessoal` e o provedor `claude`

#### Scenario: Escolher conta do mesmo provedor

- **WHEN** a conta Claude do espaço Pesquisa foi apagada, há uma conta Claude `trabalho` e uma conta Cursor `cursor-1`, e a pessoa abre Escolher conta
- **THEN** a lista mostra `trabalho`
- **THEN** a lista não mostra `cursor-1`

#### Scenario: Espaço migrado

- **WHEN** `espaco.json` não tem provedor
- **THEN** o espaço é do Cursor
