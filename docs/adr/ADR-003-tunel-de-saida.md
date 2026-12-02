# ADR-003 — Túnel de saída

**Estado:** aceite  
**Data:** 2026-12-01  
**Atualizado:** 2026-12-02

## Contexto

O computador ligado à internet alcança a internet. A porta que o processo abre fica atrás do roteador, num endereço privado. O celular no 5G, fora de casa, não chega nesse endereço. Abrir porta no roteador não resolve quando o provedor filtra a entrada.

A run local precisa continuar neste disco, com arquivo ainda não commitado. A nuvem do app segue outro caminho e não substitui isso.

## Decisão

1. A pessoa liga e desliga o túnel na página Túnel. Ele começa desligado.
2. Ao ligar, este processo abre uma ligação para fora e a mantém. O celular alcança o processo pelo endereço que a página passa a mostrar, de qualquer rede, inclusive o 5G.
3. A pessoa não cria conta e não abre porta no roteador. Ligar basta para o endereço aparecer.
4. O ponto do meio só carrega a ligação. Quem confere o segredo é este processo. A chave da plataforma não entra no túnel, no log nem no celular.
5. A página Celular continua com o endereço da rede da casa. Fora de casa, o app usa o endereço do túnel. O segredo é o mesmo.
6. Desligar o túnel, ou encerrar o processo, fecha o caminho de fora. Em casa, o endereço da rede local segue enquanto o processo estiver no ar.
7. Se a ligação de saída cair, a página mostra a falha e o endereço de fora deixa de valer até a pessoa ligar de novo.
8. A ferramenta do ponto do meio é o quick tunnel do `cloudflared`, sem conta e sem credencial gravada. O comando aponta para a escuta da casa em `127.0.0.1`. A página Túnel confere se o binário está no `PATH` ou em `~/.local/bin`. Se não estiver, pergunta e, com confirmação, baixa o binário oficial do Linux para `~/.local/bin` e não o executa nessa instalação. O teste não baixa nem executa o binário.

## Consequências

- Fora de casa, a pasta desta máquina só responde com o túnel ligado e o computador acordado.
- O arquivo modificado e ainda não commitado entra na run, porque o `cwd` continua sendo o disco daqui.
- Uma credencial da ferramenta, se ela exigir, fica nesta máquina. Não entra no git, no log nem no celular. O quick tunnel usado aqui não grava credencial. O binário instalado pela página fica em `~/.local/bin` e também não entra no git.
- O quick tunnel termina TLS no ponto do meio e encaminha o HTTP. Esse ponto enxerga o pedido, inclusive o segredo do celular, e não o confere. A conferência continua neste processo. A chave da plataforma não entra no comando.

## Referências

- [02 — requisitos](../02-requisitos.md) (RF-008, RNF-002)
- [ADR-002](ADR-002-rede-e-segredo.md)
