## Context

A fundação escuta em `127.0.0.1` e a página Celular já liga para `/tunel`. Essa rota ainda responde 404. A escuta da casa está em `0.0.0.0:8765` e confere o segredo. O caderno manda ligar um caminho de saída, sem conta e sem porta no roteador (RF-008, RNF-002, RNF-004, ADR-003). O desenho está em `docs/design/tunel.html`.

O domínio de pastas, chave e processo não abre socket e não lê segredo. O túnel é rede. Ele fica no caso de uso. A bridge do SDK continua em `127.0.0.1`. A fundação não escolheu a ferramenta. O ponto 8 do ADR-003 passa a nomeá-la nesta change.

## Goals / Non-Goals

**Goals:**

- Página Túnel com os estados do desenho: desligado, ligando, ligado, caiu e a confirmação de desligar.
- Ao ligar, abrir uma ligação de saída até a escuta da casa e mostrar o endereço público.
- Desligar, cair ou encerrar o processo fecha esse caminho. A escuta da casa segue quando só o túnel sai.
- O teste não usa a rede e não executa o binário.

**Non-Goals:**

- Run, lista pelo app e troca de segredo ou de chave.
- `cursor-sdk` e pacote Python novo.
- Servir a janela pelo túnel.
- Instalar o `cloudflared` ou gravar credencial dele.

## Decisions

1. O domínio não guarda endereço, não abre socket e não vê o segredo. O caso de uso liga, desliga e observa a queda. Pastas, chave e segredo não entram nesse caso de uso.
2. A ferramenta é o quick tunnel do `cloudflared`. O comando é `cloudflared tunnel --url http://127.0.0.1:<porta da casa> --no-autoupdate`. Não há conta, arquivo de credencial nem token. O endereço aceito é `https://<rótulo>.trycloudflare.com`. A porta 443 é a que o celular no 5G alcança. Um relé em porta alta ficaria de fora.
3. O alvo é a escuta da casa, em loopback, não a porta da janela. Quem confere o segredo continua sendo essa escuta. A página da janela não sai por esse caminho. A chave da plataforma não entra no comando.
4. Sem a escuta da casa, ou sem o binário, ou se o processo sair antes do endereço, a página fica no estado caiu: o aviso «O endereço de fora deixou de valer.» e o botão de ligar. Nenhum endereço antigo permanece.
5. O teste injeta o abridor. O abridor de verdade lê a saída do processo e descarta o resto. Essa saída não vai para o log. A saída do `cloudflared` pode conter o endereço. O log da casa continua método, caminho e status.
6. `GET /tunel` mostra o estado. `POST /tunel/ligar` abre. `GET /tunel?acao=desligar` pede confirmação. `POST /tunel/desligar` fecha. Cancelar volta sem fechar. O botão de ligar fica ocupado no envio, no próprio documento. Copiar lê o campo só de leitura no navegador.
7. Encerrar o processo fecha o túnel e as duas escutas. Desligar o túnel não fecha a escuta da casa nem a janela.
8. O quick tunnel termina TLS no ponto do meio e encaminha HTTP. Esse ponto enxerga o pedido, inclusive o segredo do celular, e não o confere. A conferência fica neste processo. Isso entra no ADR-003 como consequência. A rede da casa já leva o mesmo pedido sem TLS.

## Risks / Trade-offs

- [O ponto do meio enxerga o segredo do celular] → A chave da plataforma não entra no comando nem na página. O segredo continua conferido aqui. Outro relé com TLS até esta máquina pediria certificado e conta, fora do ADR-003.
- [O `cloudflared` não está no PATH] → Ligar cai no estado de falha. O processo não instala o binário e a janela continua.
- [O endereço muda a cada ligação] → A página mostra o desta ligação. A anterior deixa de valer ao cair ou desligar.
- [O desenho mostra um host fictício sem esquema] → A página mostra a URL `https` inteira. Sem o esquema o celular não sabe a porta.
- [A ligação cai com o processo no ar] → O abridor avisa a queda, o endereço some e a escuta da casa segue.

## Migration Plan

Não há arquivo novo no disco do usuário. Encerrar mata o processo do túnel se ele existir. Não existe passo de rollback de dado.

## Open Questions

Nenhuma. A ferramenta, o alvo e o formato do endereço ficam decididos acima.
