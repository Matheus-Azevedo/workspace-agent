# atualizacoes

## Purpose

Instalar sem compilar, procurar versões novas pelo Início e trocar para elas, com volta se a nova não abrir.

## Requirements

### Requirement: Página Atualizações

O Início SHALL ter a página Atualizações, com a versão instalada do programa, do editor, da extensão do Claude e do último app a conectar. SHALL dizer quando foi a última busca. Uma falha na busca SHALL aparecer, e SHALL NOT ser mostrada como «Em dia».

#### Scenario: Versão nova

- **WHEN** há uma versão publicada mais nova que a instalada
- **THEN** a página mostra as duas versões, as notas e o botão Atualizar

#### Scenario: Sem rede

- **WHEN** a busca falha
- **THEN** a página diz que não conseguiu procurar e mantém a data da última busca que deu certo

#### Scenario: App do celular

- **WHEN** o app conecta com o segredo certo e diz a versão dele
- **THEN** a página mostra essa versão; com um app que não a diz, mostra «Não informada»

### Requirement: Atualizar com volta

Atualizar SHALL preparar a versão nova ao lado da atual e trocar só no fim. SHALL NOT começar a troca com um espaço aberto ou uma run em curso, nem fechar a janela de um espaço pela pessoa. Se a preparação ou a primeira abertura falhar, a versão anterior SHALL continuar valendo.

#### Scenario: Preparação falha

- **WHEN** o editor novo não compila ou não baixa
- **THEN** nada muda no que está em uso e a página diz o passo que falhou

#### Scenario: Run em curso

- **WHEN** a versão nova está pronta e há uma run em curso
- **THEN** a troca espera e a página diz por quê

#### Scenario: Espaço aberto

- **WHEN** a versão nova está pronta e há janela de espaço aberta
- **THEN** o botão de reiniciar não vale e a página diz quais espaços fechar

#### Scenario: Versão nova não abre

- **WHEN** a versão nova não desenha o Início
- **THEN** a anterior volta e reabre, e o Início diz o que houve

### Requirement: Nada sem o clique

O programa SHALL procurar no máximo uma vez por dia, com opção de desligar. SHALL NOT instalar sem a pessoa pedir, nem mandar na busca dado que identifique a pessoa ou o computador.

#### Scenario: Busca desligada

- **WHEN** a pessoa desliga a busca diária
- **THEN** só o botão Procurar agora procura

### Requirement: Instalar sem compilar

Uma versão publicada SHALL poder ser instalada com um comando, sem clonar o repositório nem compilar o editor. O pacote SHALL ser conferido com o resumo publicado antes de ser aberto. A senha de administrador SHALL ser pedida só para a sandbox do editor, e SHALL NOT ser pedida de novo a cada atualização.

#### Scenario: Primeira instalação

- **WHEN** a pessoa roda o instalador num computador sem o programa
- **THEN** a última versão publicada fica em uso, com o ícone na área de trabalho e no menu

#### Scenario: Já instalado

- **WHEN** a pessoa roda o instalador com uma versão já em uso
- **THEN** nada muda e o instalador indica a página Atualizações

#### Scenario: Pacote trocado

- **WHEN** o arquivo baixado não bate com o resumo publicado
- **THEN** nada é instalado e o instalador diz por quê
