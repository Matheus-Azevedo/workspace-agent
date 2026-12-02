## Context

A escuta da casa já confere o segredo e responde `204` em qualquer caminho autenticado. A janela guarda pastas e a chave, e o domínio recusa uma run local quando não há chave. O `cursor-sdk` ainda não está no `pyproject.toml`. A fundação deixou essa dependência para esta change. A bridge continua em `127.0.0.1` (ADR-002). A janela não mostra a run (ADR-001).

O domínio de pastas, chave e processo não abre socket e não lê segredo. A run fala com o SDK. Ela fica no caso de uso e num adaptador.

## Goals / Non-Goals

**Goals:**

- O celular autenticado lê a lista, abre um agente local numa pasta cadastrada, recebe texto e ferramenta em linhas, continua no mesmo agente e cancela a run ativa.
- Sem chave, sem pasta da lista ou sem o diretório, o SDK não é chamado.
- O teste não abre rede, não lê chave real e não sobe a bridge.

**Non-Goals:**

- Tela de run na janela, modelo escolhido pela pessoa, imagens, MCP e cloud runtime.
- Cadastrar pasta pelo celular.
- Remote Control.

## Decisions

1. O domínio guarda o id do agente, o id da run, o estado e as linhas já vistas. Não importa `cursor_sdk`, não abre socket e não vê chave nem segredo. O caso de uso consulta o portão da chave e o catálogo, e chama um porto injetável.
2. O adaptador é o único que importa `cursor_sdk`, e só na hora de abrir. Ele usa `AsyncClient.launch_bridge` num fio com o próprio event loop, porque este processo é um servidor e o cliente síncrono não se mistura com o assíncrono. O modelo é `auto`: o runtime local exige modelo, e um id fixo pode não existir na conta. O `cwd` é o caminho da pasta cadastrada. A chave do arquivo vai em `api_key`. Não há `cloud`. O endereço e o token da bridge não saem do adaptador.
3. A escuta da casa ganha rotas. O restante autenticado continua `204`, para a conferência do segredo não mudar. `GET /pastas` devolve nome e caminho. `POST /runs` cria. `GET /runs/{agentId}/{runId}` escreve uma linha JSON por evento. `POST /runs/{agentId}` continua. `POST /runs/{agentId}/{runId}/cancel` cancela.
4. Cada linha é `assistant` com texto, `tool` com nome e estado, ou `status` com o estado da run. Argumento e resultado da ferramenta ficam de fora: o caderno pede a ferramenta numa linha, e esse miolo muda entre versões do SDK. A linha de estado fecha a resposta.
5. O caso de uso guarda as linhas já emitidas. Uma segunda leitura da mesma run repete essas linhas e o estado, sem abrir outra run. O stream do SDK só se consome uma vez.
6. Uma continuação com run ainda em `running` responde `409` e o texto «Já existe uma run.». O SDK também só aceita uma run por vez. Cancelar uma run que já não está em `running` responde `409` e «Essa run já não pode ser cancelada.». A run cancelada permanece cancelada. Outro prompt no mesmo agente cria outra run.
7. Sem chave, `409` e «Sem chave gravada, uma run local não começa.». Pasta ausente da lista, `404` e «Essa pasta não está na lista.». O caminho deixou de ser diretório, `404` e «Essa pasta não existe.». Prompt vazio, `400` e «Informe o prompt.». Falha ao abrir o SDK, `502` e «A run não começou.». A mensagem do SDK não vai para a resposta: ela pode ecoar a chave.
8. O log da casa continua método, caminho e status. Corpo, chave, segredo e token da bridge não entram. A página da janela não ganha campo de prompt.
9. Encerrar o processo fecha o cliente do SDK, se ele tiver subido, além das duas escutas e do túnel. Fechar sem nunca ter aberto é vazio.

## Risks / Trade-offs

- [O `cursor-sdk` não está no ambiente de teste] → O teste injeta o porto. O import fica dentro do adaptador e não corre na coleta.
- [A mensagem de erro do SDK repete a chave] → A resposta de falha é a frase fixa.
- [O stream só pode ser lido uma vez] → O caso de uso repete as linhas guardadas.
- [O modelo `auto` não serve para a conta] → A run não começa e a página Chave continua com a chave gravada.
- [A bridge padrão escuta fora de loopback] → O adaptador não publica o endereço. Se a API obrigar um host público, a implementação para e isso vira anotação, não um desvio silencioso do ADR-002.

## Migration Plan

`pyproject.toml` passa a depender de `cursor-sdk`. Não há arquivo novo de usuário. Encerrar fecha o cliente. Tirar a dependência desfaz a run e deixa pastas, chave, segredo e túnel como estão.

## Open Questions

Nenhuma. Rotas, modelo, linhas e o porto injetável ficam decididos acima.
