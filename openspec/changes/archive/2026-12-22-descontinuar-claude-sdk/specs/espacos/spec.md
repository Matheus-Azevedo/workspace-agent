## ADDED Requirements

### Requirement: Provedor claude descontinuado

Espaço ou conta gravados com `provider` `claude` SHALL continuar a ser lidos como `claude` e SHALL NOT ser lidos como `cursor`. O Início SHALL mostrar o espaço e a conta como «descontinuado», com a orientação de criar um espaço `claude-extension`. O espaço descontinuado SHALL NOT abrir, nem pelo Início, nem pelo lançador dele, e o runtime dele SHALL sair antes de gravar. O Início SHALL NOT oferecer, nele, Abrir, Escolher conta, Editar diretórios nem Recriar atalho; Apagar espaço SHALL continuar, com confirmação. Na conta, SHALL continuar Sair e Apagar, e SHALL NOT haver Trocar. O app SHALL NOT apagar nem regravar `espaco.json`, `conversations.json`, os arquivos de conversa, `espacos/<id>/claude/` nem o registro da conta por causa da descontinuação. A chave e a chave Admin dessa conta SHALL NOT sair em pedido nenhum. O servidor SHALL recusar criar conta `claude`, criar espaço com conta `claude`, dar conta `claude` a um espaço e trocar a chave de uma conta `claude`. Numa conta descontinuada com chave Admin gravada, Contas SHALL avisar que Apagar a remove.

#### Scenario: Espaço legado não abre

- **WHEN** há `espacos/pesquisa/espaco.json` com `provider` `claude` e a pessoa abre o Início
- **THEN** o espaço Pesquisa aparece como descontinuado, sem Abrir, com a orientação de criar um espaço `claude-extension`
- **WHEN** o pedido de abrir esse espaço chega ao servidor
- **THEN** nenhum runtime sobe e nenhum arquivo do espaço muda

#### Scenario: Lançador antigo

- **WHEN** a pessoa aciona o lançador de um espaço descontinuado
- **THEN** o runtime sai sem gravar e a mensagem diz que o provedor foi descontinuado

#### Scenario: Conta legada não vira Cursor

- **WHEN** `accounts.json` tem uma conta com `provider` `claude` e o Início é aberto
- **THEN** Contas a mostra como descontinuada
- **THEN** nenhum pedido a `api.cursor.com` leva a chave dela
- **THEN** o registro continua com `provider` `claude`

#### Scenario: Chave Admin parada

- **WHEN** `accounts.json` tem uma conta `claude` com `adminKey` e a pessoa abre Contas
- **THEN** a conta diz que Apagar remove a chave Admin gravada
- **THEN** o valor da chave não está na tela

#### Scenario: Criar recusado

- **WHEN** chega `addAccount` com `provider` `claude`, ou a criação de um espaço com uma conta `claude`
- **THEN** o pedido é recusado e nada é gravado

#### Scenario: Apagar pela pessoa

- **WHEN** a pessoa confirma Apagar espaço num espaço descontinuado
- **THEN** `espacos/<id>/` e o lançador saem, como num espaço qualquer
