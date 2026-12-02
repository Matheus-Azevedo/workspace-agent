## Context

A change `pastas` entrega a lista e as ações. A página em `http.py` é HTML sem folha de estilo. O desenho da janela está em `docs/design/base.css` e na tela `.screen` de `docs/design/pastas.html`. O arquivo de desenho também mostra um catálogo, com navegação entre telas e várias variantes ao mesmo tempo. Isso é para abrir no navegador. Na janela do produto cabe uma tela.

A spec `pastas` proíbe oferecer chave, segredo e túnel. As abas dessas páginas ficam nas changes delas.

## Goals / Non-Goals

**Goals:**

- A página servida usa as classes da tela Pastas: `topbar`, `brand`, `phrase`, `item`, `btn`, `dialog`, `notice`.
- `GET /base.css` entrega `docs/design/base.css` e uma regra para a tela ocupar a janela.
- O diálogo de cadastro e o de retirada seguem o desenho. Nome repetido marca o campo e usa a frase «Já existe uma pasta com esse nome.»

**Non-Goals:**

- Abas Chave, Celular e Túnel.
- O estado Gravando.
- Alterar o arquivo de desenho.

## Decisions

1. A folha servida é o arquivo `docs/design/base.css`, lido do repositório. O produto não ganha uma segunda cópia. No fim da resposta, três regras fazem a tela ocupar a janela: o fundo da tela, sem a borda de cartão do catálogo.
2. A página é a `div.screen`, não o `main.sheet` do arquivo de desenho. A marca não aponta para o índice. A única aba é Pastas, com `href="/"`.
3. «Escolher outra» reenvia o formulário para `POST /pastas/escolher`. Não há formulário dentro de formulário.
4. O caso de uso passa a guardar o código da recusa. A página só muda o campo e a frase. A lista e o aviso «Nada foi gravado.» continuam iguais.
5. O estado Gravando não aparece. O cadastro termina na resposta do `POST`.

## Risks / Trade-offs

- [O CSS do desenho muda] → A janela lê o mesmo arquivo. Um ajuste visual no desenho aparece no produto.
- [A tela cheia não é o cartão do catálogo] → O miolo é o mesmo. A borda e o fundo cinza existem para empilhar variantes no arquivo.
