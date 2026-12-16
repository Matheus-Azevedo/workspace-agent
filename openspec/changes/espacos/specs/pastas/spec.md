## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Pasta não se troca na janela

A janela de um espaço SHALL NOT ter aba Pastas, seletor de pasta nem troca de pasta. A janela SHALL NOT chamar `vscode.openFolder` para trocar o que está aberto. Mudar os diretórios SHALL acontecer no Início e SHALL valer na próxima subida do runtime do espaço, ou na hora se não houver run em curso.

#### Scenario: Configurações sem Pastas

- **WHEN** a pessoa abre Configurações na janela de um espaço
- **THEN** não há aba Pastas

#### Scenario: Diretório acrescentado com o espaço aberto

- **WHEN** a pessoa acrescenta um diretório no Início com o espaço aberto e sem run em curso
- **THEN** a janela do espaço passa a mostrar esse diretório
