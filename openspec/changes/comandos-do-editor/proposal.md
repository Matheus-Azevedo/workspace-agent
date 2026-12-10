## Why

A casca de `janela-do-editor` mostra só o que está em `docs/design/editor.html`. O workbench clonado traz mais recursos do que esse desenho. Eles saem da janela agora. Esta change guarda os que valem a pena e os abre depois, sem inventar tela.

## What Changes

- Ctrl+Shift+P passa a oferecer: buscar e substituir no arquivo, buscar e substituir na pasta, ir para a definição, ver referências, renomear, ver a diferença, preparar a alteração, gravar a alteração, novo terminal, dividir o editor, formatar o arquivo, atalhos de teclado e o depurador.
- Nenhum desses vira ícone nem metade. A faixa continua a de `janela-do-editor`.
- O depurador abre pelo comando, com ponto de parada, até existir um desenho para ele.
- Copilot, Agents, entrar com conta Microsoft, o marketplace da Microsoft e a tela de boas-vindas continuam de fora.

## Capabilities

### New Capabilities

- `comandos-do-editor`: os recursos úteis do workbench que o desenho não mostra, abertos pela lista de comandos.

### Modified Capabilities

## Impact

- Depende da lista de comandos e da faixa fechadas em `janela-do-editor`.
- Não muda o chat, as configurações nem a galeria.
- Não se implementa código até que seja pedido.

## Non-goals

- Não implementar enquanto a pessoa não pedir.
- Não desenhar tela nova para esses comandos.
- Não pôr ícone novo na faixa.
- Não trazer de volta Copilot, Agents, a conta Microsoft, o marketplace da Microsoft nem as boas-vindas.
- Não repetir o checkout, que já fica na barra azul de `janela-do-editor`.
