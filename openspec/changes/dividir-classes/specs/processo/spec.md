## ADDED Requirements

### Requirement: Uma classe por aba de Configurações

Cada aba de Configurações SHALL ter a própria classe e o próprio estado. `EditorSettings` SHALL só montar o documento e entregar a ação à aba dela.

#### Scenario: Ação de uma aba

- **WHEN** a janela manda uma ação de Repositórios
- **THEN** a aba Repositórios a executa, com o mesmo resultado de antes da divisão
