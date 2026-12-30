# Desenho

As pastas saíram das importações que já existiam. O primeiro agrupamento juntava celular e servidor e criava círculos entre eles e as telas; por isso a escuta de um espaço (`space/`) ficou separada do que é um por máquina (`machine/`), e o que os dois usam para falar com o celular desceu para `network/`.

A tabela está em [Arquitetura](../../../docs/03-arquitetura-e-stack.md).

Sobra uma volta, entre `core/copy_store.py` e `tools/mcp_servers.py`. O teste a lista como exceção e falha se surgir outra, ou se ela sumir e continuar listada.

Um processo aberto antes da mudança procura no lugar antigo o que ainda não carregou (consumo e ditado). Reabrir as janelas e o guia resolve.
