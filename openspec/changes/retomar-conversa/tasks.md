<!-- github-issue: Matheus-Azevedo/workspace-agent#11 -->

## 1. Relação local

- [ ] 1.1 Gravar, fora do repositório e legível só pelo usuário, o `agentId` e o nome da pasta ao abrir uma run. O arquivo não leva prompt, chave nem segredo. Retirar a pasta tira a conversa. Cobre o requisito Arquivo sem o pedido, com os testes dos cenários Gravação ao abrir e Pasta retirada.

## 2. Celular

- [ ] 2.1 Servir `GET /conversas` com o segredo, devolvendo `agentId` e nome da pasta, e recusar sem segredo. Cobre o requisito Lista de conversas retomáveis, com os testes dos cenários Lista depois de subir de novo e Sem segredo.
- [ ] 2.2 Em `POST /runs/{agentId}`, retomar o agente na pasta cadastrada quando o processo subiu de novo. Se o SDK não achar, responder 404 e tirar o item da relação. O domínio não chama o SDK. Cobre o requisito Continuação no mesmo agente, com os testes dos cenários Depois de encerrar o processo e Agente que o SDK não acha.

## 3. Caderno

- [ ] 3.1 Quando a implementação for pedida, registrar na visão e nos requisitos que a conversa do celular sobrevive ao encerramento do processo.
