<!-- github-issue: Matheus-Azevedo/workspace-agent#7 -->

## 1. Caso de uso

- [x] 1.1 Registrar a run no domínio sem SDK, sem socket e sem segredo, e recusar chave ausente, prompt vazio, nome fora da lista e diretório ausente sem chamar o porto. Cobre os requisitos Domínio não chama o SDK, Sem chave a run não começa, Prompt vazio e Pasta da lista, com os testes dos cenários Registro sem SDK, Pedido sem chave, Prompt em branco, Nome ausente e Diretório ausente.
- [x] 1.2 Abrir o agente no caminho da pasta, com modelo `auto` e sem runtime de nuvem, e responder 201 sem a chave e sem o segredo. Cobre o requisito Agente local na pasta, com o teste do cenário Run criada.

## 2. Escuta da casa

- [x] 2.1 Servir `GET /pastas` com nome e caminho, sem o segredo. Cobre o requisito Celular lê a lista, com o teste do cenário Lista autenticada.
- [x] 2.2 Servir a run em linhas de texto, ferramenta e estado, e registrar no log só método, caminho e status. Cobre o requisito Acompanhar em linhas, com o teste do cenário Linhas da run.
- [x] 2.3 Continuar no mesmo agente, recusar run ocupada, cancelar sem retomar, abrir outra run depois do cancelamento, recusar cancelamento tardio e recusar pedido sem segredo. Cobre os requisitos Continuação no mesmo agente, Run ocupada, Cancelar termina a run, Run que já terminou não cancela e Pedido sem segredo, com os testes dos cenários Outro prompt, Segunda run recusada, Run cancelada, Continuação depois do cancelamento, Cancelamento tardio e Sem segredo.

## 3. Adaptador e processo

- [x] 3.1 Declarar `cursor-sdk` e traduzir texto e ferramenta em linhas, sem argumento e sem importar o pacote na coleta dos testes. O cliente só abre na hora da run.
- [x] 3.2 Encerrar fecha o cliente do SDK, e a página da janela continua sem campo de prompt. Cobre, na spec processo, os requisitos Encerrar para de escutar e Página identifica o processo, com os testes dos cenários Processo encerrado e Leitura da raiz.
