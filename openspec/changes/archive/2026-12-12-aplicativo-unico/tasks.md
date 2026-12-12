<!-- github-issue: Matheus-Azevedo/workspace-agent#20 -->

## 1. Aplicativo

- [x] 1.1 Fazer o que a pessoa abre ser um aplicativo em que a janela e o runtime Python sobem juntos. O `cursor-sdk` continua, com runtime local. Não entra outro SDK
- [x] 1.2 Ao fechar, gravar o diretório desta cópia e encerrar a janela e o runtime. Minimizar deixa os dois no ar
- [x] 1.3 Manter a escuta do celular, o segredo, o túnel e a bridge em `127.0.0.1`. Recusar pedido sem segredo. A chave não sai na resposta nem no log
- [x] 1.4 Deixar a janela como em `docs/design/editor.html`. Sem ícone novo, sem aba movida e sem cópia nova

## 2. Teste

- [x] 2.1 Testar que abrir sobe a janela e a escuta juntas, que o pedido com segredo responde sem a chave, que o pedido sem segredo é recusado, que minimizar mantém a escuta e que fechar encerra a janela e o runtime
