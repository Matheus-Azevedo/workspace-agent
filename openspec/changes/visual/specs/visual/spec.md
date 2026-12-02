## ADDED Requirements

### Requirement: Página usa a tela do desenho

A página em `127.0.0.1` SHALL usar a tela Pastas do desenho, com barra, frase, lista e botão de escolher, e SHALL linkar a folha `/base.css`. SHALL NOT oferecer chave, segredo ou túnel.

#### Scenario: Leitura da raiz com a tela

- **WHEN** a lista está vazia e o cliente pede `GET /`
- **THEN** o corpo contém `class="screen"`, `class="topbar"` e `workspace-agent`
- **THEN** o corpo linka `/base.css`
- **THEN** o corpo contém `Nenhuma pasta ainda.` e `Escolher pasta`
- **THEN** o corpo não tem chave, segredo nem túnel

### Requirement: Folha é a do desenho

`GET /base.css` SHALL devolver o conteúdo de `docs/design/base.css` e a regra que faz a tela ocupar a janela.

#### Scenario: Leitura da folha

- **WHEN** o cliente pede `GET /base.css`
- **THEN** a resposta é 200 e o corpo contém `.topbar` e `.screen { min-height: 100%`

### Requirement: Diálogo de cadastro

Depois da escolha, a página SHALL abrir o diálogo com o caminho, o nome sugerido e as frases do desenho.

#### Scenario: Diálogo depois da escolha

- **WHEN** a pessoa escolhe um diretório
- **THEN** a página contém `Cadastrar pasta`, `Único nesta máquina.` e `Escolhido no computador.`
- **THEN** a página mostra o caminho e o nome do diretório

### Requirement: Recusa marca o nome repetido

Nome repetido SHALL marcar o campo e SHALL mostrar a frase do desenho, além de «Nada foi gravado.»

#### Scenario: Nome já usado na tela

- **WHEN** a pessoa cadastra um nome que já está na lista
- **THEN** a página contém `Já existe uma pasta com esse nome.`
- **THEN** a página contém `Nada foi gravado.`

### Requirement: Diálogo de retirada

A confirmação SHALL usar o diálogo do desenho, com cancelar e retirar.

#### Scenario: Confirmação na tela

- **WHEN** a pessoa pede para retirar um nome da lista
- **THEN** a página contém a pergunta com esse nome
- **THEN** a página contém `Cancelar` e `O celular deixa de ver essa pasta.`
