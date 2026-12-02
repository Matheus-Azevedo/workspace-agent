## Why

A aba Túnel já aparece na janela, e `GET /tunel` ainda responde 404. Sem o caminho de fora, o celular no 5G não alcança este processo (RF-008, RNF-002, ADR-003). A escuta da casa e o segredo já existem. A run continua neste disco.

## What Changes

- A página Túnel, em `127.0.0.1`, passa a ligar e desligar o túnel. Ele começa desligado. A tela servida segue `docs/design/tunel.html` e o CSS de `docs/design/base.css`.
- Ao ligar, este processo abre uma ligação de saída e a mantém. A página mostra o endereço em que o celular alcança a escuta da casa de qualquer rede. O segredo continua o da página Celular.
- Desligar, ou encerrar o processo, fecha só o caminho de fora. A escuta da casa segue. Se a ligação cair, a página diz isso e o endereço de fora deixa de valer.
- O ponto do meio é o quick tunnel do `cloudflared`, sem conta e sem porta no roteador. O binário já precisa estar na máquina. Esta change não instala pacote Python.
- O [ADR-003](../../../docs/adr/ADR-003-tunel-de-saida.md) nomeia essa ferramenta. A fundação não a escolheu.

## Capabilities

### New Capabilities

- `tunel`: ligar e desligar o caminho de fora, mostrar o endereço, e avisar quando a ligação cair.

### Modified Capabilities

- `processo`: encerrar o processo também fecha o túnel, se estiver ligado. A janela continua em `127.0.0.1`.

## Impact

- Código em `src/workspace_agent/` e testes em `tests/`. `GET /tunel` passa a existir. A página não mostra o segredo nem a chave da plataforma.
- Sem `cursor-sdk` e sem biblioteca nova. O teste não abre rede e não chama o `cloudflared`.
- O app ainda não lê a lista nem abre run.

## Non-goals

- O app ler a lista, criar, acompanhar, continuar ou cancelar a run (RF-002, RF-003, RF-004, RF-005).
- Trocar o segredo ou a chave (RF-006, RF-007).
- Servir a página da janela pelo túnel. Quem sai é a escuta da casa.
- Remote Control e a conversa já aberta no editor (RNF-003).
- Instalar o `cloudflared` ou guardar credencial dele.
