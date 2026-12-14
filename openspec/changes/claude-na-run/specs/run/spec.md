## ADDED Requirements

### Requirement: Adaptador pela conta

`Runs` SHALL falar com uma porta só. Essa porta SHALL abrir e retomar pelo provedor da conta do pedido e SHALL enviar, direcionar, ler, cancelar e conferir se o agente está vivo pela forma do id: `claude-` vai para o adaptador Claude, o resto para o adaptador do Cursor. O domínio SHALL NOT importar nenhum dos dois SDKs.

#### Scenario: Conversa restaurada

- **WHEN** o processo sobe com uma conversa `claude-<uuid>` e outra `agent-…` em `conversations.json` e a pessoa envia texto em cada uma
- **THEN** a primeira vai para o adaptador Claude
- **THEN** a segunda vai para o adaptador do Cursor

### Requirement: Uma run por vez nos dois provedores

Um `POST /runs` que abre outro agente enquanto já existe run em `running`, de qualquer provedor, SHALL responder 409 e SHALL dizer que já existe uma run. Sem chave na conta em uso, Cursor ou Claude, a run SHALL NOT começar.

#### Scenario: Claude com Cursor em curso

- **WHEN** uma run do Cursor está em `running` e chega um pedido de abrir agente com a conta Claude em uso
- **THEN** a resposta é 409 e diz que já existe uma run
- **THEN** o adaptador Claude não é chamado

### Requirement: Celular na mesma API

O celular SHALL listar, continuar e parar as conversas Claude pelas mesmas rotas. A resposta SHALL NOT trazer a chave nem o provedor de autenticação.

#### Scenario: Lista do celular

- **WHEN** o celular autenticado pede a lista de conversas e há uma conversa Claude
- **THEN** ela aparece com id do agente, pasta e estado
- **THEN** a resposta não contém a chave
