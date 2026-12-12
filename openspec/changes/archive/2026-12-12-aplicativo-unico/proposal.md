## Why

A pessoa abre um programa e encontra o editor e o agente juntos. Hoje `scripts/abrir-janela` sobe o processo Python e esse processo lança o `code-oss` com `--wait`. O Cursor nesta máquina, versão 3.34.8, é um aplicativo só: o workbench e o agente saem juntos. Esta change faz o mesmo com este produto. O desenho já fechado permanece. O celular continua cliente da mesma API. Vem logo depois de `configuracoes-do-editor` e antes de `chat-do-editor`.

## What Changes

- O que a pessoa abre passa a ser um aplicativo. O workbench e o agente sobem juntos nele. Fechar a janela grava o diretório desta cópia e encerra os dois. Minimizar deixa os dois no ar.
- A escuta do celular, o segredo, o túnel e a bridge em `127.0.0.1` ficam nesse aplicativo. As rotas que o app já usa continuam. A chave da plataforma não vai para o celular.
- O runtime continua Python e `cursor-sdk`, com `local` e `cwd` numa pasta cadastrada. Não entra outro SDK.
- Os dois gits continuam: este repositório e o fork em `Remote-Agent/code-oss`. O aplicativo é a embalagem, não a fusão das árvores.
- A janela continua a de `docs/design/editor.html`: faixa, duas metades, listagem de Arquivos que recolhe, Configurações no último ícone. Esta change não redesenha tela.

## Capabilities

### New Capabilities

- `aplicativo-unico`: o workbench e o agente no mesmo aplicativo, com a API do celular que já existe e o desenho que já está fechado.

### Modified Capabilities

## Impact

- Depende de `janela-do-editor` e de `configuracoes-do-editor`. `chat-do-editor`, `extensoes-do-editor`, `comandos-do-editor` e `skills-na-run` vêm depois e não mudam de desenho.
- RF-001, RF-006, RF-007, RF-008, RNF-001 e RNF-002 continuam. A decisão de embalagem está no ADR-004. ADR-002 e ADR-003 continuam.
- Não se implementa código até que seja pedido.
