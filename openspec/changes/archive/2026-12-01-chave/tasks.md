<!-- github-issue: Matheus-Azevedo/workspace-agent#4 -->

## 1. Domínio

- [x] 1.1 Registrar no domínio a presença da chave, o nome e o e-mail, sem segredo e sem socket. Cobre o requisito Domínio não guarda o segredo, com os testes dos cenários Sem chave a run local não começa e Com chave a run local pode começar.

## 2. Caso de uso e arquivo

- [x] 2.1 Gravar e trocar só depois do confirmador, e apagar em seguida. Cobre os requisitos Gravar só depois da conta, Recusa não grava, Trocar só depois da nova e Apagar tira a chave deste computador.
- [x] 2.2 Persistir o arquivo fora do repositório, modo `0600`, sem ler `CURSOR_API_KEY`. Cobre o cenário Conta aceita e o cenário Ambiente com variável.

## 3. Conta

- [x] 3.1 Confirmar com a stdlib em `GET /v1/me`, mapeando `200`, `401`, `403` e falha de rede. O teste injeta o confirmador e não abre rede.

## 4. Página

- [x] 4.1 Servir `GET /chave` sem chave, com a frase de que a run local não começa. Cobre o requisito Página sem chave, com o teste do cenário Leitura sem chave.
- [x] 4.2 Aceitar `POST /chave` e `POST /chave/apagar`, com os diálogos de trocar e apagar. Cobre os cenários Conta aceita, Conta aceita sem e-mail, Campo vazio, Chave recusada, Sem permissão, Sem rede, Nova aceita, Nova recusada e Apagar. A resposta não devolve a chave.
