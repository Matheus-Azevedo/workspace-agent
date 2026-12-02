# atalho

## Purpose

Gravar na área de trabalho um lançador desta cópia do projeto.

## Requirements

### Requirement: Botão do atalho

A aba Configurações SHALL mostrar a seção Área de trabalho antes da lista de pastas, com o botão Criar atalho. O clique SHALL gravar `workspace-agent.desktop` na área de trabalho desta pessoa. O `Exec` SHALL apontar para `scripts/abrir-janela` desta cópia do projeto. Se esse arquivo não existir, a página SHALL dizer que não foi possível criar o atalho e SHALL NOT gravar o arquivo.

#### Scenario: Botão na página

- **WHEN** o cliente pede `GET /`
- **THEN** a seção Área de trabalho aparece depois de Túnel e antes de Pastas
- **THEN** o corpo oferece Criar atalho

#### Scenario: Atalho desta cópia

- **WHEN** a pessoa clica em Criar atalho e o script desta cópia existe
- **THEN** a área de trabalho recebe `workspace-agent.desktop`
- **THEN** o `Exec` aponta para `scripts/abrir-janela` desta cópia
- **THEN** o `Icon` aponta para o ícone próprio desta cópia
- **THEN** a página diz que o atalho foi criado

#### Scenario: Script ausente

- **WHEN** a pessoa clica em Criar atalho e o script desta cópia não existe
- **THEN** a página diz que não foi possível criar o atalho
- **THEN** o arquivo da área de trabalho não é gravado
