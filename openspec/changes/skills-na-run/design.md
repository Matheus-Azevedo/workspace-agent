## Context

O celular abre um agente local com `agents.create` e `LocalAgentOptions(cwd=pasta)`. Essa chamada não pede `setting_sources`. O runtime então não recebe as fontes `user`, `project` e `plugins`. A skill de PDF vive nesta máquina e instrui o agente a trabalhar no disco. O formulário de perguntas é ferramenta do Cursor. No app, a ferramenta vira uma linha com nome e estado. Não há opções nem volta da escolha.

A pessoa pediu para guardar a ideia e não implementar agora.

## Goals / Non-Goals

**Goals:**

- A run local criada por este processo carrega as skills do usuário, da pasta escolhida e dos plugins.
- Uma pergunta com opções chega ao celular, a pessoa escolhe, e a run recebe essa escolha antes de seguir.

**Non-Goals:**

- Implementar antes de a pessoa pedir.
- Copiar skills para cada pasta.
- Embutir a lista de skills no prompt.
- Formulário só na janela.
- Logar o texto da skill, a chave ou o segredo.

## Decisions

1. Pedir as fontes na criação. `LocalAgentOptions` ganha `setting_sources` com `user`, `project` e `plugins`. A skill continua no lugar em que o Cursor já a guarda. A run na pasta escolhida passa a enxergá-la. Copiar o arquivo para cada repositório espalha a skill e fica velho.
2. A pergunta atravessa a escuta da casa. O app mostra o texto e as opções e devolve a escolha com o segredo. A run só segue com essa escolha. A linha “nome · concluída” permanece para as outras ferramentas.
3. O domínio não vê o SDK nem o segredo. O adaptador lê a pergunta na stream e publica o que o celular precisa. A resposta volta pelo mesmo porto.

## Risks / Trade-offs

- [A skill depende de programa neste computador] → a run tenta o trabalho aqui. Se o programa falta, a resposta diz a falha. Esta change não instala pacote.
- [A run espera a escolha] → o celular mostra a pergunta enquanto a run está em curso. Sem resposta, a run não inventa a opção.
- [Plugin desta sessão do editor pode não ser o mesmo conjunto do runtime local] → entram as fontes que o SDK aceita nesta máquina. A lista deste chat não é copiada à mão.

## Migration Plan

Nada migra. Runs já abertas continuam sem as fontes novas. Rollback é voltar a criar o agente só com `cwd`.

## Open Questions

- A pessoa ainda não pediu para implementar.
- O formato exato da pergunta na stream do SDK fica para o code-spec, quando a implementação for pedida.
