## ADDED Requirements

### Requirement: Skills desta máquina na run local

Ao criar o agente local, o processo SHALL pedir as fontes `user`, `project` e `plugins`. A run SHALL usar as skills dessas fontes na pasta escolhida. O prompt SHALL NOT receber a lista de skills colada como texto. O log SHALL NOT trazer o texto da skill, a chave nem o segredo.

#### Scenario: Run com a skill de PDF

- **WHEN** a skill de PDF está disponível para o usuário nesta máquina e o celular abre uma run numa pasta cadastrada pedindo um PDF
- **THEN** o agente é criado com as fontes `user`, `project` e `plugins`
- **THEN** o pedido segue sem a lista de skills escrita no prompt

#### Scenario: Log sem a skill

- **WHEN** a run usa uma skill desta máquina
- **THEN** a aba Logs não contém o texto da skill nem a chave
