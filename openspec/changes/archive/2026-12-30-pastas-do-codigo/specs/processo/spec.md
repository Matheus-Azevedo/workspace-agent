## ADDED Requirements

### Requirement: Pastas por assunto

O código de `src/workspace_agent/` SHALL ficar em pastas por assunto. Uma pasta SHALL importar só as que a arquitetura permite. Os comandos que sobem o processo e o guia SHALL continuar os mesmos.

#### Scenario: Importação fora da regra

- **WHEN** um arquivo importa uma pasta que a dele não pode importar
- **THEN** o teste falha e diz o arquivo e a pasta
