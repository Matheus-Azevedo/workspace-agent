# chave

## Purpose

Gravar, trocar e apagar a chave da plataforma neste processo, depois de confirmar na conta, sem devolvê-la.

## Requirements

### Requirement: Página sem chave

`GET /chave` em `127.0.0.1` SHALL mostrar o campo de chave e a ação de validar e gravar quando não houver chave neste computador. A página SHALL dizer que uma run local não começa. O corpo SHALL NOT conter segredo de plataforma.

#### Scenario: Leitura sem chave

- **WHEN** não há chave gravada e o cliente pede `GET /chave`
- **THEN** a resposta é 200 e o corpo oferece validar e gravar
- **THEN** o corpo diz que uma run local não começa

### Requirement: Domínio não guarda o segredo

O domínio SHALL registrar só a presença da chave, o nome visível e o e-mail visível. Sem registro, o domínio SHALL recusar o começo de uma run local. O domínio SHALL NOT abrir socket, ler o segredo nem chamar a conta.

#### Scenario: Sem chave a run local não começa

- **WHEN** o domínio não tem chave registrada
- **THEN** o começo de uma run local é recusado e nenhum socket foi aberto pelo domínio

#### Scenario: Com chave a run local pode começar

- **WHEN** o domínio tem uma chave registrada
- **THEN** o começo de uma run local deixa de ser recusado por falta de chave

### Requirement: Gravar só depois da conta

O processo SHALL confirmar a chave em `GET https://api.cursor.com/v1/me` antes de gravar. Com sucesso, SHALL guardar o nome `apiKeyName` e, quando vier, o e-mail `userEmail`, SHALL esvaziar o campo e SHALL NOT mostrar a chave de novo. O arquivo SHALL ficar fora do repositório, legível só pelo usuário. O processo SHALL NOT ler `CURSOR_API_KEY`.

#### Scenario: Conta aceita

- **WHEN** a pessoa envia uma chave e a conta responde `200` com nome e e-mail
- **THEN** a página mostra esse nome e esse e-mail
- **THEN** a resposta não contém a chave enviada
- **THEN** o arquivo fora do repositório fica com permissão só do usuário

#### Scenario: Conta aceita sem e-mail

- **WHEN** a pessoa envia uma chave e a conta responde `200` com nome e sem e-mail
- **THEN** a página mostra o nome e não inventa e-mail

#### Scenario: Campo vazio

- **WHEN** a pessoa envia a chave vazia
- **THEN** a conta não é chamada e nada é gravado

#### Scenario: Ambiente com variável

- **WHEN** o ambiente tem `CURSOR_API_KEY` e não há chave gravada por esta página
- **THEN** `GET /chave` continua sem chave gravada e o corpo não contém o valor dessa variável

### Requirement: Recusa não grava

`401` SHALL NOT gravar e a página SHALL dizer que a chave não serve. `403` SHALL NOT gravar e a página SHALL dizer que a chave não tem permissão para agentes. Sem rede, tempo esgotado ou outro status, SHALL NOT alterar a chave já gravada e a página SHALL dizer que não houve rede para confirmar.

#### Scenario: Chave recusada

- **WHEN** a conta responde `401`
- **THEN** nada é gravado e a página diz que essa chave não serve

#### Scenario: Sem permissão

- **WHEN** a conta responde `403`
- **THEN** nada é gravado e a página diz que essa chave não tem permissão para agentes

#### Scenario: Sem rede

- **WHEN** a confirmação não chega e já existe uma chave gravada
- **THEN** a chave anterior continua e a página diz que não há rede para confirmar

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
