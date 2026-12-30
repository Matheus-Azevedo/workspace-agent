## ADDED Requirements

### Requirement: Data da conversa

A lista de conversas SHALL mostrar a data da última mudança do conteúdo de cada conversa. Subir o espaço, abrir a aba ou regravar o mesmo conteúdo SHALL NOT mudar essa data. Conversa sem data gravada SHALL usar a do arquivo do Cursor e, sem ele, a do arquivo da conversa.

#### Scenario: Espaço reaberto

- **WHEN** o espaço sobe de novo e nenhuma conversa mudou
- **THEN** cada conversa mantém a data que tinha

#### Scenario: Conversa de antes desta versão

- **WHEN** a conversa não tem data gravada e o Cursor tem o arquivo dela
- **THEN** ela recebe a data desse arquivo

### Requirement: Limpeza das conversas paradas

A limpeza SHALL vir desligada. Com `conversasDias` de 1 a 3650 em `guia.json`, conversa do Cursor sem mudança há mais dias que isso SHALL ser apagada na subida do espaço e, com o espaço fechado, pelo guia, na subida dele e a cada 6 horas. A conversa em andamento SHALL NOT ser apagada. O guia SHALL pular o espaço aberto. Nas contas de `contas-claude/`, o guia SHALL gravar o mesmo prazo em `cleanupPeriodDays` e SHALL manter as outras configurações.

#### Scenario: Conversa além do prazo

- **WHEN** o prazo é de 15 dias e uma conversa está parada há mais que isso
- **THEN** ela sai da lista e o arquivo dela é apagado
- **THEN** uma conversa parada há menos dias continua

#### Scenario: Sem prazo ou prazo inválido

- **WHEN** `conversasDias` não existe ou não é um número de 1 a 3650
- **THEN** nada é apagado

#### Scenario: Espaço aberto

- **WHEN** o guia faz a limpeza com o espaço aberto
- **THEN** ele não mexe nesse espaço
