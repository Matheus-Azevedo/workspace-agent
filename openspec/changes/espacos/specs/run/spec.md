## MODIFIED Requirements

### Requirement: Celular lê a lista

A escuta da casa do guia SHALL devolver um item por espaço, com `name` igual ao nome do espaço e `path` igual à raiz principal, a quem apresentar o segredo. O corpo SHALL NOT conter o segredo nem a chave da plataforma.

#### Scenario: Lista autenticada

- **WHEN** o celular pede `GET /pastas` com o segredo
- **THEN** a resposta é 200 e o corpo traz o nome e a raiz principal de cada espaço
- **THEN** o corpo não contém o segredo

### Requirement: Pasta da lista

`POST /runs` SHALL recusar nome que não é espaço e espaço cuja raiz principal deixou de ser diretório, sem chamar o porto e sem alterar os espaços. Diretório não principal que deixou de existir SHALL ficar fora dos `dirs` dessa run, e a run SHALL abrir.

#### Scenario: Nome ausente

- **WHEN** o celular pede uma run com um nome que não é espaço
- **THEN** a resposta é 404 e diz que essa pasta não está na lista
- **THEN** o porto não é chamado

#### Scenario: Diretório ausente

- **WHEN** o nome é de um espaço e a raiz principal não é um diretório
- **THEN** a resposta é 404 e diz que essa pasta não existe
- **THEN** o porto não é chamado

### Requirement: Agente local na pasta

Com chave gravada e espaço válido, `POST /runs` SHALL abrir o agente no runtime do espaço, com `cwd` na raiz principal, `dirs` nos outros diretórios e o prompt, e SHALL responder 201 com o id do agente, o id da run e o estado `running`. A resposta SHALL NOT conter a chave, o segredo, a credencial interna nem o token da bridge. O porto SHALL receber runtime local, a conta do espaço e o modelo escolhido no espaço, e SHALL NOT receber runtime de nuvem.

#### Scenario: Run criada

- **WHEN** há chave gravada e o celular envia um espaço com dois diretórios e um prompt
- **THEN** a resposta é 201 e traz o id do agente, o id da run e o estado `running`
- **THEN** o porto recebe `cwd` na raiz principal, `dirs` no outro diretório, o prompt e a conta do espaço, sem runtime de nuvem
- **THEN** a resposta não contém a chave nem o segredo

### Requirement: Comandos da pasta

`GET /comandos?pasta=` com o nome de um espaço e o segredo SHALL listar os arquivos `.cursor/commands/*.md` de todos os diretórios do espaço e os de `~/.cursor/commands/` desta máquina. Cada item SHALL trazer o nome e a descrição, e SHALL NOT trazer o corpo do comando. Se o mesmo nome existir no espaço e na máquina, vale o do espaço. Nomes repetidos entre diretórios SHALL ser separados pelo nome do projeto. Um prompt que é exatamente esse nome SHALL ir para a run como o corpo do arquivo. O texto guardado na conversa SHALL continuar sendo o que a pessoa digitou.

#### Scenario: Lista sem o corpo

- **WHEN** um diretório do espaço tem um comando `/opsx-fluxo` com descrição e corpo
- **THEN** `GET /comandos` do espaço traz o nome e a descrição, sem o corpo

#### Scenario: Comandos de dois diretórios

- **WHEN** um diretório tem `/deploy` e o outro tem `/teste`
- **THEN** `GET /comandos` do espaço traz os dois

#### Scenario: A run recebe o corpo

- **WHEN** o celular envia `/opsx-fluxo` nesse espaço
- **THEN** a run recebe o corpo do arquivo e a conversa guarda `/opsx-fluxo`
