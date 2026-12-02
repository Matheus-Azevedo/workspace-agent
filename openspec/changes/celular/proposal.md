## Why

A aba Celular já aparece na janela, e `GET /celular` ainda responde 404. Sem o segredo gerado aqui e sem o endereço da casa, o celular não autentica neste processo (RF-006, RNF-002, ADR-002). A lista e a chave já ficam nesta máquina. O túnel e a run esperam essa credencial.

## What Changes

- A página Celular, em `127.0.0.1`, passa a mostrar o endereço desta máquina na rede da casa e o segredo gerado aqui. A tela servida segue `docs/design/celular.html` e o CSS de `docs/design/base.css`.
- O processo gera o segredo. A pessoa copia. Ela não digita um segredo inventado. Gerar outro invalida o anterior na hora. As pastas e a chave continuam.
- O segredo fica neste processo, num arquivo desta máquina, fora do repositório. Não entra em log nem na resposta da escuta da casa.
- A janela continua só em `127.0.0.1`. Uma segunda escuta atende a rede da casa e recusa pedido sem o segredo. Essa escuta não serve a página.
- **BREAKING** para a spec `processo`: a frase «escuta apenas em `127.0.0.1`» deixa de valer para o processo inteiro. A janela segue em loopback. A casa passa a ter a própria escuta.

## Capabilities

### New Capabilities

- `celular`: mostrar o endereço da casa e o segredo, copiar, gerar outro, e recusar pedido da casa sem esse segredo.

### Modified Capabilities

- `processo`: a janela permanece em `127.0.0.1`. O processo também escuta a rede da casa. Encerrar fecha as duas escutas.

## Impact

- Código em `src/workspace_agent/` e testes em `tests/`. `GET /celular` passa a existir. A escuta da casa não devolve o segredo.
- Sem `cursor-sdk`, sem biblioteca nova e sem a bridge sair de `127.0.0.1`.
- O app ainda não lê a lista nem abre run. O túnel continua desligado.

## Non-goals

- Página Túnel e o caminho de fora (RF-008).
- O app ler a lista, criar, acompanhar, continuar ou cancelar a run (RF-002, RF-003, RF-004, RF-005).
- Enviar a chave da plataforma ao celular (RNF-001).
- Remote Control e a conversa já aberta no editor (RNF-003).
