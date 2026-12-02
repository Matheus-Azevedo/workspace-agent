## Why

Pastas, chave, segredo e túnel já estão neste processo, e a run ainda não existe. Sem ela, o celular não abre um agente na pasta desta máquina (RF-003, RF-004, RF-005). Sem chave gravada, essa run não pode começar (RF-007).

## What Changes

- O celular, com o segredo da página Celular, lê os nomes da lista e pede uma run numa pasta cadastrada. O processo cria um agente do `cursor-sdk` com runtime local e `cwd` nesse caminho.
- Enquanto o pedido está aberto, a resposta entrega o texto do assistente e cada ferramenta numa linha, com o estado da run.
- Uma continuação entra no mesmo agente. Cancelar termina a run ativa. A run cancelada não retoma.
- Sem chave gravada, o processo recusa começar. A chave, o segredo e o token da bridge não entram na resposta nem no log.
- A janela não ganha tela de run.

## Capabilities

### New Capabilities

- `run`: o celular lista as pastas, cria o agente local, acompanha, continua e cancela.

### Modified Capabilities

- `processo`: encerrar também fecha a bridge do SDK. A página da janela continua sem campo de run.

## Impact

- Código em `src/workspace_agent/` e testes em `tests/`. A escuta da casa ganha as rotas da run. A janela em `127.0.0.1` não muda de abas.
- `cursor-sdk` passa a ser dependência. O teste usa um portão falso, sem rede, sem chave e sem a bridge.
- O app em `cloud-agent` ainda não chama estas rotas.

## Non-goals

- Desenhar a run na janela. Quem dirige é o app.
- Escolher modelo, imagens no prompt, MCP e cloud runtime.
- Remote Control e a conversa já aberta no editor (RNF-003).
- Cadastrar ou retirar pasta pelo celular. Isso continua na página local (RF-002).
- Instalar outra biblioteca além do `cursor-sdk`.
