## ADDED Requirements

### Requirement: Comandos úteis na lista

Ctrl+Shift+P SHALL oferecer estes comandos do workbench: buscar no arquivo, substituir no arquivo, buscar na pasta, substituir na pasta, ir para a definição, ver referências, renomear, ver a diferença, preparar a alteração, gravar a alteração, novo terminal, dividir o editor, formatar o arquivo, atalhos de teclado e depurador. A faixa de ícones SHALL permanecer a de `janela-do-editor`. Estes comandos SHALL NOT ganhar ícone nem metade. O checkout SHALL continuar na barra azul.

#### Scenario: A lista abre o comando

- **WHEN** a pessoa abre Ctrl+Shift+P e escolhe buscar na pasta
- **THEN** a busca na pasta do workbench abre
- **THEN** a faixa continua com Arquivos, Worktree, Terminal, Logs, Extensões e Configurações

#### Scenario: O comando não vira ícone

- **WHEN** a janela abre depois desta change
- **THEN** a faixa não tem ícone de busca, git, depurador nem atalhos

### Requirement: O que continua de fora

A lista que esta IDE oferece SHALL NOT incluir Copilot, Agents, entrar com conta Microsoft, o marketplace da Microsoft nem a tela de boas-vindas.

#### Scenario: Recurso sem desenho

- **WHEN** a pessoa abre Ctrl+Shift+P
- **THEN** Copilot, Agents, entrar com conta Microsoft, o marketplace da Microsoft e as boas-vindas não aparecem como comando desta IDE

### Requirement: Depurador pelo comando

O comando de depurador SHALL abrir o depurador do workbench, com ponto de parada. Ele SHALL NOT criar ícone na faixa enquanto não houver desenho. Ao fechar, a metade que estava aberta SHALL voltar.

#### Scenario: Abrir e fechar o depurador

- **WHEN** a pessoa escolhe o depurador em Ctrl+Shift+P e depois o fecha
- **THEN** o depurador do workbench abre com ponto de parada
- **THEN** a faixa não ganha ícone
- **THEN** a metade anterior volta
