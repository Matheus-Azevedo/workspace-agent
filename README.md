# Remote-Agent Máquina

Processo local, não oficial, que abre uma run nova do Grok Build na pasta desta máquina. O app Android, no projeto irmão [`../cloud-agent`](../cloud-agent/README.md), fala com este processo e dirige a run. A janela daqui configura pastas, a chave da plataforma, o segredo do celular e o túnel de saída. Ela abre sem barra de endereço e sem abas, em `127.0.0.1`.

A chave fica neste processo e não vai para o celular. O celular autentica com o segredo mostrado na página Celular. Em casa ele usa o endereço dessa página. Fora de casa, com o túnel ligado, usa o endereço da página Túnel. A bridge do SDK permanece em `127.0.0.1`.

A conversa já aberta no editor não entra neste canal. Remote Control, o app de iOS e o `/remote` ficam de fora.

Este repositório é público, licença Apache-2.0. O caderno está em [`docs/`](docs/README.md). Quem for implementar com IA começa por [`AGENTS.md`](AGENTS.md). O código entra numa change OpenSpec, em paralelo com o app.

## Em inglês

Unofficial local process that starts a new Grok Build run in a folder on this computer. Its window, with no address bar and no tabs, configures folders, the platform API key, the phone secret, and an outbound tunnel. At home the phone uses the LAN address. Away from home, with the tunnel on, it uses the tunnel address. The Android app talks only to this process and directs the run. The platform key stays here. An editor chat already open on the computer stays on that computer. No connection to iOS Remote Control.

## Documentos

| Documento                                          | Conteúdo                                            |
| -------------------------------------------------- | --------------------------------------------------- |
| [Visão e escopo](docs/01-visao-e-escopo.md)        | O que o processo é                                  |
| [Requisitos](docs/02-requisitos.md)                | O que a primeira versão faz                         |
| [Arquitetura](docs/03-arquitetura-e-stack.md)      | SDK, rede e camadas                                 |
| [Convenções](docs/CONVENCOES-APP.md)               | Regras para o código                                |
| [ADR-001](docs/adr/ADR-001-processo-python-sdk.md) | Python, `cursor-sdk` e janela sem barra de endereço |
| [ADR-002](docs/adr/ADR-002-rede-e-segredo.md)      | Bridge em loopback e segredo para o celular         |
| [ADR-003](docs/adr/ADR-003-tunel-de-saida.md)      | Túnel de saída para o celular fora de casa          |
