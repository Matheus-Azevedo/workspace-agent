## Why

O editor existe para o celular alcançar as conversas nascidas neste processo. O Cursor não entrega o chat já aberto nele. Esta change é essa metade, integrada com o app. O processo continua o runtime e a run usa a chave da conta em uso. Esta change vem depois de `janela-do-editor` e de `configuracoes-do-editor`. O texto veio da change `ide` e da issue 14, sem corte. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`.

## What Changes

- O chat segue o do Cursor: abas, histórico, modos, modelos e os tipos de mensagem. Markdown, pensamento, plano, pergunta com alternativas e as linhas de ferramenta.
- Com a run em curso, enviar direciona essa run. O fio mostra Trabalhando, o passo que está acontecendo e o texto à medida que chega. Parar cancela. A recusa de run já existente não vale para esse envio.
- Quando os outros modelos da conta esgotam, o chat troca para o Composer e avisa. Essa troca usa o sinal de limite do período da conta, não o gasto de um agente. O aviso fica na mesma largura do compositor. Mais uso abre a página de gasto da conta. Se os dois bolsos incluídos esgotam, a run nomeada não começa.
- Direcionar chama `steer` da run em curso. Se a conta recusar, a tela diz que a mensagem não entrou. O fio mostra os eventos na hora. Cada conta tem o seu cliente. Retomar chama `resume` com o agente gravado.
- A barra da direita do fio é a do Cursor no Dark+: fina, sem trilho, com o polegar arredondado. Não é a barra do sistema.
- No fim da faixa, o mais fica na frente do ícone de histórico. O ícone é um relógio, com o nome acessível Histórico.
- Cada conversa fica na pasta e na conta em que nasceu. Trocar pasta ou conta troca as abas e o histórico. O chat novo nasce na pasta escolhida e na conta em uso. Sair de uma conta tira ela da lista e deixa os fios, os servidores MCP e o perfil de navegador no disco. Relogar não apaga. Apagar remove os dessa conta.
- Fechar a janela guarda as conversas em `conversations.json`, na raiz do diretório desta cópia definido em `janela-do-editor`. Cada uma traz o id do agente, a pasta, a conta e o fio, sem chave, segredo ou token. O arquivo aberto volta pelo workbench, em `editor/`. Essas conversas são as que o celular lista, continua e para em Diretório local. O celular as recebe pela API.
- O plano é um cartão: nome e Construir na mesma linha, tarefas abaixo. Não é o selo do plano da conta. A imagem gerada é uma prévia no fio.
- A pergunta com alternativas desta IDE está aqui. A escuta que entrega essa pergunta ao celular e recebe a escolha fica em `skills-na-run`. A tela fica no app.
- Quando o processo encerra e sobe de novo, a continuação usa o mesmo agente já salvo. Não abre um agente novo nem cola o texto antigo. A lista do celular é a dessas conversas, a mesma do editor.

## Capabilities

### New Capabilities

- `chat-do-editor`: o chat do editor e o que o celular alcança em Diretório local, como em `docs/design/editor.html`.

### Modified Capabilities

## Impact

- Depende da casca e das contas e pastas. A run continua no processo Python. O app continua cliente.
- Não se implementa código até que seja pedido.
