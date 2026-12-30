## ADDED Requirements

### Requirement: Página Atualizações

O Início SHALL ter a página Atualizações, com a versão instalada do programa, do editor, da extensão do Claude e do último app a conectar. SHALL dizer quando foi a última busca. Uma falha na busca SHALL aparecer, e SHALL NOT ser mostrada como «Em dia».

#### Scenario: Versão nova

- **WHEN** há uma versão publicada mais nova que a instalada
- **THEN** a página mostra as duas versões, as notas e o botão Atualizar

#### Scenario: Sem rede

- **WHEN** a busca falha
- **THEN** a página diz que não conseguiu procurar e mantém a data da última busca que deu certo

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
