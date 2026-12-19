# pastas

## Purpose

Listar, escolher, cadastrar e retirar pasta nesta máquina.

## Requirements

### Requirement: Lista vazia

A página SHALL informar que não há pasta quando a lista não tem item.

#### Scenario: Nenhuma pasta

- **WHEN** a lista não tem item e o cliente pede `GET /`
- **THEN** o corpo contém `Nenhuma pasta ainda.`

### Requirement: Cadastrar diretório existente

O Início SHALL gravar nome e caminho absoluto de um diretório num espaço quando o nome ainda não está nesse espaço e o caminho é um diretório que existe nesta máquina. O mesmo caminho SHALL poder estar noutro espaço.

#### Scenario: Cadastro aceite

- **WHEN** a pessoa acrescenta ao espaço um nome novo com um diretório que existe
- **THEN** o espaço passa a ter esse nome e esse caminho

### Requirement: Nome repetido não muda a lista

Nome já usado no mesmo espaço SHALL ser recusado e o espaço SHALL permanecer igual.

#### Scenario: Nome já usado

- **WHEN** a pessoa acrescenta ao espaço um nome que já está nele
- **THEN** o espaço permanece igual
- **THEN** o Início diz que nada foi gravado

### Requirement: Nome vazio não muda a lista

Nome vazio SHALL ser recusado e a lista SHALL permanecer igual.

#### Scenario: Nome vazio

- **WHEN** a pessoa cadastra com o nome vazio
- **THEN** a lista permanece igual
- **THEN** a página diz que nada foi gravado

### Requirement: Caminho inválido não muda a lista

Caminho relativo, ausente ou que não é diretório SHALL ser recusado e a lista SHALL permanecer igual.

#### Scenario: Caminho que não é pasta

- **WHEN** a pessoa cadastra um caminho que não existe ou não é diretório
- **THEN** a lista permanece igual
- **THEN** a página diz que nada foi gravado

#### Scenario: Caminho relativo

- **WHEN** a pessoa cadastra um caminho que não é absoluto
- **THEN** a lista permanece igual

### Requirement: Escolher pasta no computador

A escolha SHALL vir de um seletor de diretório desta máquina, aberto no Início, ao criar um espaço ou ao editar os diretórios dele. O caminho mostrado SHALL ser o devolvido pelo seletor. A janela de um espaço SHALL NOT abrir esse seletor.

#### Scenario: Seletor devolve um diretório

- **WHEN** a pessoa pede para escolher no Início e o seletor devolve um caminho
- **THEN** o Início mostra esse caminho
- **THEN** o Início sugere o nome do diretório

#### Scenario: Seletor cancelado ou ausente

- **WHEN** a pessoa pede para escolher e o seletor não devolve caminho
- **THEN** o espaço permanece igual

### Requirement: Retirar não apaga o diretório

Retirar SHALL tirar o diretório do espaço e SHALL NOT apagar o diretório no disco. Retirar o último diretório SHALL ser recusado. Retirar a raiz principal SHALL passar esse papel ao diretório seguinte.

#### Scenario: Retirada confirmada

- **WHEN** a pessoa confirma a retirada de um diretório de um espaço com dois
- **THEN** o espaço deixa de ter esse diretório
- **THEN** o diretório continua no disco

#### Scenario: Último diretório

- **WHEN** a pessoa tenta retirar o único diretório do espaço
- **THEN** o espaço permanece igual

### Requirement: Lista sobrevive ao arranque

Os diretórios de cada espaço SHALL voltar quando o runtime ou o guia sobem de novo, lidos de `espacos/<id>/espaco.json`.

#### Scenario: Novo arranque

- **WHEN** o runtime do espaço sobe de novo
- **THEN** os diretórios lidos são os que foram gravados

### Requirement: Página usa a tela do desenho

A página em `127.0.0.1` SHALL usar a tela Configurações do desenho, com barra, as abas Configurações e Logs, as seções Chave, Celular, Túnel, Área de trabalho e Pastas, frase, lista e botão de escolher, e SHALL linkar a folha `/base.css`. A lista de pastas SHALL ser o último bloco da página. A seção Área de trabalho SHALL vir antes da lista.

#### Scenario: Leitura da raiz com a tela

- **WHEN** a lista está vazia e o cliente pede `GET /`
- **THEN** o corpo contém `class="screen"`, `class="topbar"` e `workspace-agent`
- **THEN** o corpo linka `/base.css`
- **THEN** o corpo contém `Nenhuma pasta ainda.` e `Escolher pasta`
- **THEN** o corpo contém as abas Configurações e Logs
- **THEN** a lista de pastas vem depois das seções Chave, Celular, Túnel e Área de trabalho

### Requirement: Folha é a do desenho

`GET /base.css` SHALL devolver o conteúdo de `docs/design/base.css` e a regra que faz a tela ocupar a janela.

#### Scenario: Leitura da folha

- **WHEN** o cliente pede `GET /base.css`
- **THEN** a resposta é 200 e o corpo contém `.topbar` e `.screen { min-height: 100%`

### Requirement: Diálogo de cadastro segue o desenho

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

### Requirement: Diálogo de retirada segue o desenho

A confirmação SHALL usar o diálogo do desenho, com cancelar e retirar.

#### Scenario: Confirmação na tela

- **WHEN** a pessoa pede para retirar um nome da lista
- **THEN** a página contém a pergunta com esse nome
- **THEN** a página contém `Cancelar` e `O celular deixa de ver essa pasta.`

### Requirement: Domínio não consulta o disco

O domínio SHALL recusar nome repetido sem abrir socket, sem ler segredo e sem consultar o disco.

#### Scenario: Recusa no domínio

- **WHEN** o domínio recebe um nome que já está na lista
- **THEN** a lista do domínio não muda
- **THEN** nenhum socket foi aberto pelo domínio

### Requirement: Pasta não se troca na janela

A janela de um espaço SHALL NOT ter aba Pastas, seletor de pasta nem troca de pasta. A janela SHALL NOT chamar `vscode.openFolder` para trocar o que está aberto. Mudar os diretórios SHALL acontecer no Início e SHALL valer na próxima subida do runtime do espaço, ou na hora se não houver run em curso.

#### Scenario: Configurações sem Pastas

- **WHEN** a pessoa abre Configurações na janela de um espaço
- **THEN** não há aba Pastas

#### Scenario: Diretório acrescentado com o espaço aberto

- **WHEN** a pessoa acrescenta um diretório no Início com o espaço aberto e sem run em curso
- **THEN** a janela do espaço passa a mostrar esse diretório
