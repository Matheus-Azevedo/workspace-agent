## ADDED Requirements

### Requirement: Uma classe por aba de Configurações

Cada aba de Configurações SHALL ter a própria classe e o próprio estado. `EditorSettings` SHALL só montar o documento e entregar a ação à aba dela.

#### Scenario: Ação de uma aba

- **WHEN** a janela manda uma ação de Repositórios
- **THEN** a aba Repositórios a executa, com o mesmo resultado de antes da divisão

### Requirement: Uma trava para as conversas

Só a porta pública de `Runs` SHALL travar o estado das conversas. As partes SHALL soltar essa trava apenas em volta de uma chamada ao SDK. Uma conversa com o SDK parado SHALL NOT impedir as outras de enviar, cancelar ou aparecer na tela.

#### Scenario: Conversas ao mesmo tempo

- **WHEN** várias conversas enviam, cancelam e são lidas ao mesmo tempo, com o SDK lento
- **THEN** todas terminam e nenhuma recebe linha de outra
