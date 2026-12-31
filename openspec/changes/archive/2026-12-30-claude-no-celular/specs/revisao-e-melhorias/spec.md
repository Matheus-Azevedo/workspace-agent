## MODIFIED Requirements

### Requirement: API no Início

O Início SHALL mostrar os pedidos do celular ao guia, com método, rota sem ids, espaço, origem, retorno, tempo e motivo da falha. A lista SHALL ficar só na memória do guia, com no máximo 200 linhas. O pedido, a resposta do agente, o segredo, os ids e o endereço do túnel SHALL NOT aparecer. As rotas SHALL aparecer agrupadas por assunto, e cada grupo SHALL dizer se vale para o Cursor, para o Claude ou para os dois. O pedido de um espaço SHALL dizer o agente dele. Testar SHALL existir só nas consultas e SHALL NOT subir o runtime de um espaço fechado. Em janela larga, a página SHALL caber na altura da janela, com a rolagem dentro das listas.

#### Scenario: Pedido recusado

- **WHEN** o celular responde a uma pergunta que já foi respondida
- **THEN** a linha mostra 409, e o clique nela mostra o motivo sem a resposta enviada

#### Scenario: Teste com o espaço fechado

- **WHEN** a pessoa testa os comandos e nenhum espaço está aberto
- **THEN** a página diz que o teste abriria um espaço, e nenhum runtime sobe

#### Scenario: Guia anterior à página

- **WHEN** o guia no ar é de uma versão sem esta página
- **THEN** a página pede para encerrar e subir o guia em Celular

#### Scenario: Rotas em grupos

- **WHEN** a pessoa abre a página API
- **THEN** as rotas aparecem em Espaços e conversas, Conversa, Perguntas, Permissões e Modelos e comandos
- **THEN** Permissões diz Claude, Modelos e comandos diz Cursor, e os outros grupos dizem os dois

#### Scenario: Pedido que vale para todos os espaços

- **WHEN** o celular lista os espaços
- **THEN** a linha do pedido não mostra um agente
