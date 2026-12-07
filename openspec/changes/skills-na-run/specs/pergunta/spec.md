## ADDED Requirements

### Requirement: Pergunta com opções no celular

Quando a run faz uma pergunta com opções, o celular autenticado SHALL receber o texto e as opções. A escolha enviada com o segredo SHALL voltar à mesma run, e a run SHALL esperar essa escolha. Pedido sem o segredo SHALL ser recusado. Uma linha só com o nome da ferramenta SHALL NOT substituir as opções.

#### Scenario: A pessoa escolhe uma opção

- **WHEN** a run faz uma pergunta com opções e o celular envia uma dessas opções com o segredo
- **THEN** a run recebe essa escolha e segue

#### Scenario: Sem segredo

- **WHEN** o cliente envia a escolha sem o segredo
- **THEN** a resposta é 401 e a run não recebe a escolha
