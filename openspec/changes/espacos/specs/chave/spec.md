## MODIFIED Requirements

### Requirement: Trocar só depois da nova

Trocar, na aba Detalhes do espaço, SHALL renovar a chave da conta do espaço. O processo SHALL confirmar a chave nova na conta e só então substituir a antiga. Se a conta devolver outro e-mail, a chave SHALL ser recusada e a tela SHALL dizer «Essa chave é de outra conta. Para usar outra conta, crie outro espaço.». Se a nova for recusada, a antiga SHALL continuar. A gravação SHALL segurar o lock de `accounts.json`.

#### Scenario: Nova aceita

- **WHEN** já existe uma chave e a conta aceita a nova com o mesmo e-mail
- **THEN** a tela passa a mostrar o nome da nova e a antiga deixa de valer
- **THEN** os outros espaços da mesma conta passam a usar a nova

#### Scenario: Nova recusada

- **WHEN** já existe uma chave e a conta recusa a nova
- **THEN** a chave anterior continua

#### Scenario: Chave de outra conta

- **WHEN** a conta aceita a nova chave com outro e-mail
- **THEN** nada é gravado
- **THEN** a tela diz que essa chave é de outra conta

### Requirement: Apagar tira a chave deste computador

Apagar uma conta SHALL acontecer em Contas, no Início, e SHALL mostrar antes os espaços que a usam. Confirmar SHALL remover a chave e o perfil `browser/<id>/` deste computador. Os espaços dessa conta SHALL continuar no disco, sem conta, e uma run local SHALL NOT começar neles até receberem uma conta. O segredo do celular não entra nesta ação.

#### Scenario: Apagar

- **WHEN** a pessoa confirma apagar uma conta usada por um espaço
- **THEN** a chave e o perfil dessa conta saem deste computador
- **THEN** o espaço continua na lista, marcado sem conta
- **THEN** uma run local nesse espaço não começa por falta de chave

## ADDED Requirements

### Requirement: Contas no Início

As contas SHALL ser da máquina e SHALL ficar em Contas, no Início, com Adicionar, Sair e Apagar. Adicionar SHALL confirmar a chave na conta antes de gravar, como em «Gravar só depois da conta». Novo espaço SHALL oferecer Adicionar conta sem sair do formulário. Vários espaços SHALL poder usar a mesma conta. Toda gravação em `accounts.json` SHALL segurar `accounts.lock`.

#### Scenario: Conta nova pelo formulário

- **WHEN** a pessoa adiciona uma conta dentro de Novo espaço e a conta aceita a chave
- **THEN** a conta aparece na escolha do espaço
- **THEN** a chave não aparece na tela

#### Scenario: Duas gravações juntas

- **WHEN** o Início adiciona uma conta enquanto um espaço troca a chave de outra
- **THEN** `accounts.json` tem as duas mudanças

### Requirement: Conta fixa do espaço

A janela de um espaço SHALL NOT trocar de conta nem listar as outras contas. A aba de conta SHALL ser Detalhes da conta do espaço. Um espaço sem conta SHALL oferecer, no Início, Escolher conta, e essa SHALL ser a única forma de dar conta a um espaço que já existe.

#### Scenario: Sem troca na janela

- **WHEN** a pessoa abre a aba de conta na janela de um espaço
- **THEN** vê Detalhes da conta do espaço
- **THEN** não há lista de contas para trocar
