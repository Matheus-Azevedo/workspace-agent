# atalho

## Purpose

Gravar na área de trabalho um lançador desta cópia do projeto.

## Requirements

### Requirement: Botão do atalho

O lançador geral SHALL ser `workspace-agent.desktop`, gravado por `scripts/instalar` na área de trabalho e no menu de aplicações, com `Exec` em `scripts/abrir-janela` desta cópia, sem argumento, e SHALL abrir o Início. Criar espaço, no Início, SHALL gravar `workspace-agent-<id>.desktop` na área de trabalho e no menu, com `Name` igual ao nome do espaço e `Exec` em `scripts/abrir-janela --espaco <id>`. Os dois SHALL usar o ícone desta cópia e SHALL ser marcados como confiáveis. Se `scripts/abrir-janela` não existir, o Início SHALL dizer que não foi possível criar o atalho e SHALL NOT gravar o arquivo; o espaço SHALL ser criado mesmo assim. Recriar atalho SHALL gravar de novo o lançador do espaço. Renomear o espaço SHALL regravar o lançador. Apagar o espaço SHALL remover o lançador das duas pastas.

#### Scenario: Lançador geral

- **WHEN** `scripts/instalar` corre o passo `atalho`
- **THEN** a área de trabalho e o menu recebem `workspace-agent.desktop`
- **THEN** o `Exec` aponta para `scripts/abrir-janela` desta cópia, sem argumento

#### Scenario: Lançador do espaço

- **WHEN** a pessoa aciona Criar espaço com o nome `workspace-neoron` e o script desta cópia existe
- **THEN** a área de trabalho e o menu recebem `workspace-agent-<id>.desktop`
- **THEN** o `Name` é `workspace-neoron` e o `Exec` é `scripts/abrir-janela --espaco <id>`
- **THEN** o `Icon` aponta para o ícone próprio desta cópia

#### Scenario: Script ausente

- **WHEN** a pessoa aciona Criar espaço e o script desta cópia não existe
- **THEN** o espaço é criado
- **THEN** o Início diz que não foi possível criar o atalho
- **THEN** nenhum lançador do espaço é gravado

#### Scenario: Espaço apagado

- **WHEN** a pessoa apaga um espaço
- **THEN** `workspace-agent-<id>.desktop` sai da área de trabalho e do menu

### Requirement: Scripts de abertura e instalação

`scripts/abrir-janela` sem argumento SHALL garantir o guia e abrir o Início. Com `--espaco <id>`, SHALL garantir o guia e abrir aquele espaço; id que não existe SHALL abrir o Início com o aviso de que o espaço não existe mais. O script SHALL NOT encerrar o processo que está na porta 8765, salvo o runtime antigo desta cópia, sem `--espaco` e sem guia. O log SHALL ser um por destino e SHALL trocar chave, segredo, credencial interna, token e URL do túnel por `***`. `scripts/instalar` SHALL manter o passo `atalho` com o mesmo id, SHALL conferir o lançador geral e os lançadores dos espaços que existem, SHALL reparar os que apontam para outro caminho e SHALL NOT criar lançador de espaço.

#### Scenario: Abrir sem argumento

- **WHEN** a pessoa corre `scripts/abrir-janela`
- **THEN** o guia está no ar e o Início abre

#### Scenario: Abrir um espaço com outro aberto

- **WHEN** Neoron está aberto e a pessoa corre `scripts/abrir-janela --espaco inova`
- **THEN** Inova abre
- **THEN** o runtime de Neoron continua no ar

#### Scenario: Instalar com espaços

- **WHEN** há dois espaços e `scripts/instalar` corre o passo `atalho`
- **THEN** o lançador geral é conferido
- **THEN** os lançadores dos dois espaços são conferidos e nenhum lançador novo é criado

#### Scenario: Mesma lista de passos

- **WHEN** `scripts/instalar --lista` corre
- **THEN** os passos são os mesmos de `STEPS` em `installer.py`
