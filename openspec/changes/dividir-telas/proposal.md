# dividir-telas

## Por quê

Cada tela do editor é um arquivo só, com estilo, estrutura e código juntos: `chat.html` tem 4.938 linhas, `configuracoes.html` 2.410 e `inicio.html` 2.349. As cores dos temas estão copiadas em quatro telas. O eslint não lê código dentro de HTML, então 5.955 linhas de JavaScript ficam sem verificação. E o chat, que mostra texto vindo do agente, não limita de onde pode vir código.

É a quinta e última etapa do plano para o projeto crescer sem se perder.

## O que muda

- Uma pasta por tela em `editor-extension/telas/`, com estrutura, estilo e código em arquivos próprios.
- O que as telas repetem fica em `telas/comum/`.
- Nas três telas grandes, o código e o estilo são separados por assunto.
- Toda tela só executa código que vem da própria extensão.

A aparência e o comportamento não mudam.

## Fora desta change

- `extension.js` (1.018 linhas), que liga as telas ao editor.
- Os desenhos em `docs/design/`.
- Framework, TypeScript ou passo de compilação para as telas.
