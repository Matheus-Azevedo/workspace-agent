## ADDED Requirements

### Requirement: Uma pasta por tela

Cada tela do editor SHALL ter a própria pasta, com estrutura, estilo e código em arquivos separados. O que duas telas ou mais usam SHALL ficar na pasta comum.

#### Scenario: Arquivo sem uso

- **WHEN** um arquivo de estilo ou de código de uma tela não é carregado por nenhuma
- **THEN** a verificação falha e diz qual é

### Requirement: Tela só executa código da extensão

Toda tela SHALL executar apenas código que vem dos arquivos da extensão. Código embutido na página ou no texto do agente SHALL NOT ser executado.

#### Scenario: Código de fora

- **WHEN** a resposta do agente ou um dado do espaço traz código para a tela
- **THEN** o editor recusa executá-lo
