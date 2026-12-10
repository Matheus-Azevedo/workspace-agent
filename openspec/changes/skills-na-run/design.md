## Context

O produto é o editor de código integrado ao app. O processo continua o runtime. A aba Skills, em `configuracoes-do-editor`, lista as skills instaladas e deixa Ligar ou Desligar sem apagar o arquivo. O chat do editor, em `chat-do-editor`, já mostra a pergunta com alternativas. A criação do agente local hoje pede só `cwd`. O plano antigo desta change carregava as fontes `user`, `project` e `plugins` inteiras e tratava o formulário do celular como o lugar da pergunta. Isso foi remodelado.

## Goals / Non-Goals

**Goals:**

- A run local usa as skills que estão ligadas nesta máquina, na pasta escolhida e nos plugins.
- A escuta entrega ao celular a mesma pergunta que o editor mostra e devolve a escolha à run.

**Non-Goals:**

- Implementar antes de a pessoa pedir.
- Copiar skills para cada pasta.
- Embutir a lista de skills no prompt.
- Desenhar a tela das opções. Ela fica na change `pergunta-na-conversa` do app.
- Logar o texto da skill, a chave ou o segredo.
- Apagar o arquivo ao desligar a skill.

## Decisions

1. A run obedece o interruptor da aba Skills. `LocalAgentOptions` pede as fontes `user`, `project` e `plugins`, e o processo tira as skills desligadas. A skill continua no lugar em que já está. Copiar o arquivo para cada repositório espalha a skill e fica velho. Carregar a fonte inteira ignoraria o Desligar.
2. A pergunta é a mesma nos dois clientes. O editor já tem o cartão. A escuta publica o texto e as opções para o celular autenticado e só segue quando a escolha volta, com o segredo. Uma linha com o nome da ferramenta não substitui as opções. A tela que a pessoa toca é do app.
3. O domínio não vê o SDK nem o segredo. O adaptador lê a pergunta na stream e publica o que o celular precisa. A resposta volta pelo mesmo porto.

## Risks / Trade-offs

- [A skill depende de programa neste computador] → a run tenta o trabalho aqui. Se o programa falta, a resposta diz a falha. Esta change não instala pacote.
- [A run espera a escolha] → o celular mostra a pergunta enquanto a run está em curso. Sem resposta, a run não inventa a opção.
- [O interruptor ainda não está gravado] → a aba Skills grava `skills.json` na raiz do diretório desta cópia. Esta change lê esse arquivo. Sem ele, não há o que filtrar.

## Migration Plan

Nada migra. Runs já abertas continuam como foram criadas. Rollback é voltar a criar o agente só com `cwd`.

## Open Questions

- O formato exato da pergunta na stream do SDK fica para o code-spec, quando a implementação for pedida.
