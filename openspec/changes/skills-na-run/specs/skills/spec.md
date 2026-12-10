## ADDED Requirements

### Requirement: Skills ligadas na run local

Ao criar o agente local, o processo SHALL carregar as skills que estão ligadas: as do usuário, as da pasta escolhida e as dos plugins. O interruptor SHALL ser lido de `skills.json`, na raiz do diretório desta cópia definido em `janela-do-editor`. Uma skill desligada SHALL NOT entrar na run e o arquivo SHALL continuar. O prompt SHALL NOT receber a lista de skills colada como texto. O log SHALL NOT trazer o texto da skill, a chave nem o segredo.

#### Scenario: Skill ligada

- **WHEN** a skill de PDF está ligada nesta máquina e o celular abre uma run numa pasta cadastrada pedindo um PDF
- **THEN** o agente é criado com essa skill
- **THEN** o pedido segue sem a lista de skills escrita no prompt

#### Scenario: Skill desligada

- **WHEN** a skill de PDF está desligada e o celular abre uma run
- **THEN** essa skill não entra no agente
- **THEN** o arquivo da skill continua

#### Scenario: Log sem a skill

- **WHEN** a run usa uma skill ligada
- **THEN** a aba Logs não contém o texto da skill nem a chave
