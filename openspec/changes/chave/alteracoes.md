# Alterações durante a construção

## 2026-12-01

O pytest da change falhou em `test_account_maps_status`. O confirmador de produção chama o abridor com `timeout` nomeado. Parte dos abridores falsos do teste não aceitava esse argumento. O teste passou a aceitar. A conta, a página e a spec não mudaram.

A tela sem chave tinha duas frases e o botão na largura do texto, colado no campo. No desenho há uma frase, e o botão ocupa a largura da coluna, 12 px abaixo do campo. O formulário passou a `display: contents`, e a frase da run local ficou na mesma frase do desenho. A spec continua exigindo esse texto no corpo.
