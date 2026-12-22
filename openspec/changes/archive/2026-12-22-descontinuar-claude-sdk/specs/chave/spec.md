## MODIFIED Requirements

### Requirement: Conta fixa do espaço

A janela de um espaço SHALL NOT trocar de conta nem listar as outras contas. A aba de conta SHALL ser Detalhes da conta do espaço. Um espaço sem conta SHALL oferecer, no Início, Escolher conta, e essa SHALL ser a única forma de dar conta a um espaço que já existe; o espaço descontinuado SHALL NOT oferecê-la. `espaco.json` SHALL gravar o provedor da conta, `cursor` ou `claude-extension` (ver `claude-extensao`), quando o espaço nasce, e esse provedor SHALL NOT mudar. `espaco.json` sem provedor SHALL ser lido como `cursor`, e com `claude` SHALL ser lido como descontinuado (ver `espacos`). Escolher conta SHALL listar só as contas do provedor do espaço.

#### Scenario: Sem troca na janela

- **WHEN** a pessoa abre a aba de conta na janela de um espaço
- **THEN** vê Detalhes da conta do espaço
- **THEN** não há lista de contas para trocar

#### Scenario: Espaço nasce com o provedor

- **WHEN** a pessoa cria o espaço Loja com a conta Cursor `cursor-1`
- **THEN** `espacos/loja/espaco.json` tem a conta `cursor-1` e o provedor `cursor`

#### Scenario: Escolher conta do mesmo provedor

- **WHEN** a conta Cursor do espaço Loja foi apagada, há uma conta Cursor `cursor-2` e uma conta de extensão «Plano», e a pessoa abre Escolher conta
- **THEN** a lista mostra `cursor-2`
- **THEN** a lista não mostra «Plano»

#### Scenario: Espaço migrado

- **WHEN** `espaco.json` não tem provedor
- **THEN** o espaço é do Cursor
