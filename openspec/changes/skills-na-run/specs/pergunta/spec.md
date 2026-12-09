## ADDED Requirements

### Requirement: A pergunta sai para o celular

Quando a run faz uma pergunta com opções, a escuta SHALL entregar ao celular autenticado o mesmo texto e as mesmas opções que o chat do editor mostra. A escolha enviada com o segredo SHALL voltar à mesma run, e a run SHALL esperar essa escolha. Pedido sem o segredo SHALL ser recusado. Uma linha só com o nome da ferramenta SHALL NOT substituir as opções. A tela que mostra as opções SHALL ficar no app.

#### Scenario: A pessoa escolhe uma opção

- **WHEN** a run faz uma pergunta com opções e o celular envia uma dessas opções com o segredo
- **THEN** a run recebe essa escolha e segue

#### Scenario: Sem segredo

- **WHEN** o cliente envia a escolha sem o segredo
- **THEN** a resposta é 401 e a run não recebe a escolha

#### Scenario: A mesma pergunta do editor

- **WHEN** o chat do editor mostra uma pergunta com alternativas
- **THEN** o celular recebe esse texto e essas alternativas
