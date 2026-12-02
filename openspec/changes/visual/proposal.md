## Why

A página Pastas já lista, escolhe, cadastra e retira, e o HTML servido não usa o desenho. `docs/design/pastas.html` é a página do produto. A aparência ficou de fora da change `pastas` e não tem change futura.

## What Changes

- A janela em `127.0.0.1` passa a usar a tela Pastas do desenho: barra, frase, itens, botões, diálogo e aviso.
- O estilo vem de `docs/design/base.css`. A tela ocupa a janela. O catálogo de variantes, com barra de endereço do arquivo de desenho, não entra no produto.
- A aba Pastas fica sozinha. Chave, Celular e Túnel continuam de fora.
- Nome repetido mostra a frase do desenho. O aviso «Nada foi gravado.» permanece.

## Capabilities

### New Capabilities

- `visual`: a página Pastas servida usa o desenho da janela.

### Modified Capabilities

- Nenhuma. Listar, cadastrar e retirar continuam na spec `pastas`.

## Impact

- `src/workspace_agent/http.py` passa a montar a tela e a servir o CSS. `folders.py` guarda o motivo da recusa para o campo marcado.
- Testes em `tests/test_visual.py`.
- Sem biblioteca nova e sem as páginas Chave, Celular e Túnel.

## Non-goals

- Implementar chave, segredo, túnel ou a run.
- Mostrar o estado Gravando. O cadastro responde na mesma ida.
- Copiar o índice e as variantes do arquivo de desenho para dentro da janela.
