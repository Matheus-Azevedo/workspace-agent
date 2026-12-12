# ADR-004 — Um aplicativo

**Estado:** aceite  
**Data:** 2026-12-12

## Contexto

O ADR-001 deixa o processo Python como pai e o Code-OSS como janela que esse processo lança. A pessoa sobe um e o outro abre em seguida. O Cursor instalado nesta máquina, versão 3.34.8, é um aplicativo: o workbench e o agente saem juntos. O celular já fala com a API deste processo e não fala com a janela.

## Decisão

1. Depois de `configuracoes-do-editor` e antes de `chat-do-editor`, a change `aplicativo-unico` faz o produto ser um aplicativo. A janela e o runtime sobem e encerram juntos.
2. O desenho permanece `docs/design/editor.html`. Esta decisão não muda faixa, metades, abas nem cópia.
3. O celular continua cliente da mesma API. O segredo, o túnel e a bridge em `127.0.0.1` continuam como no ADR-002 e no ADR-003. A chave não vai para o celular.
4. O runtime continua Python e `cursor-sdk`. Não entra outro SDK. Os gits continuam dois: este repositório e `Remote-Agent/code-oss`.
5. O código segue esta decisão. O lançador desta cópia abre o aplicativo, com a escuta no ar antes da janela. A janela aberta sem esse lançador sobe o mesmo runtime e não abre uma segunda janela.

## Consequências

- O atalho da Área de trabalho abre esse aplicativo.
- `chat-do-editor` nasce dentro do aplicativo, não num processo que a pessoa sobe à parte.
- Fundir as duas árvores git fica de fora.

## Referências

- [ADR-001](ADR-001-processo-python-sdk.md)
- [03 — arquitetura](../03-arquitetura-e-stack.md)
- `openspec/changes/aplicativo-unico/`
