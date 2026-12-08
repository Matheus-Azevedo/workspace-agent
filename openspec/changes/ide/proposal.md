## Why

O workspace deixa de ser só a janela pequena de configuração e passa a ser um editor. A pessoa decidiu construir essa IDE em cima do Code-OSS e do SDK do Cursor, reaproveitando o processo que já existe. O desenho anotado em `docs/design/editor.html` é o contrato visual. A implementação segue esse arquivo à risca.

## What Changes

- A superfície do produto passa a ser o editor. O chat ocupa uma metade e fica. A outra metade mostra uma coisa só por vez.
- O menu lateral é só de ícones, na ordem do desenho, com Configurações no fim.
- As cores de abertura são as do Dark+ deste Cursor. Temas, ícones de arquivo e ícones de produto ficam em Configurações.
- O cadastro de pastas fica em Configurações. A pasta escolhida é a que Arquivos e Worktree mostram.
- O chat segue o do Cursor: abas, histórico que sobrevive ao fechar a janela, modos e modelos.
- Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela.
- Fechar a janela guarda conversas, pasta escolhida, arquivo aberto e configurações.
- A change `conversa-na-janela` descreveu esse agente na janela pequena. Essa janela não é a superfície. A issue dela permanece aberta e não se implementa aquele `GET /`.

## Capabilities

### New Capabilities

- `ide`: o editor, o contrato visual de `docs/design/editor.html` e o que a janela guarda ao fechar.

### Modified Capabilities

## Impact

- Entra uma extensão sobre o Code-OSS. O processo Python continua o runtime: chave, pastas, runs, comandos, modelo e a API do celular. O celular continua cliente desse processo.
- Não se faz fork do Code-OSS nesta change. Não se copia asset do Cursor. Não se implementa código até que seja pedido.
- `docs/design/editor.html` manda sobre qualquer texto desta change quando os dois divergirem.
