## Context

A fundação escuta em `127.0.0.1` e a página Pastas já liga para `/celular`. Essa rota ainda responde 404. O caderno manda gerar o segredo nesta máquina, mostrá-lo com o endereço da casa e recusar pedido sem ele (RF-006, RNF-002, RNF-004, ADR-002). O desenho está em `docs/design/celular.html`.

O domínio de pastas e de chave não abre socket e não lê segredo. A escuta da casa é rede. Ela fica no adaptador. A bridge do SDK continua em `127.0.0.1`.

## Goals / Non-Goals

**Goals:**

- Página Celular com os estados do desenho: endereço e segredo, confirmação de gerar outro, botão ocupado no envio.
- Gerar o segredo neste processo, guardar fora do repositório e invalidar o anterior na hora.
- Mostrar o host e a porta em que o celular, na rede da casa, alcança este processo.
- Recusar, nessa escuta, pedido sem o segredo certo. A página não sai por ela.

**Non-Goals:**

- Túnel, leitura da lista pelo app e a run.
- `cursor-sdk` e biblioteca nova.
- Servir Pastas ou Chave na escuta da casa.
- Porta 80. O desenho omite a porta no endereço fictício. Esta máquina não escuta como root.

## Decisions

1. O domínio não guarda o segredo, não abre socket e não compara credencial. O caso de uso gera, troca e confere. Pastas e chave não entram nesse caso de uso.
2. O arquivo fica ao lado da lista, em `phone-secret.json`, modo `0600`. A primeira subida cria o valor se o arquivo ainda não existir. Gerar outro substitui o arquivo. Não há campo para a pessoa digitar um segredo.
3. O valor novo sai de `secrets.token_urlsafe` e ganha o prefixo `wsa_`, para a pessoa reconhecer a credencial deste processo. O prefixo sozinho não autentica. O exemplo `wsa_7f3a-9c21-4b80` do desenho não entra no código.
4. A janela continua em `127.0.0.1` com porta efêmera. A escuta da casa sobe em `0.0.0.0:8765`. `8765` é alta o bastante para não pedir root e estável para o app guardar o endereço. O teste injeta outro bind e não usa a rede da casa.
5. O endereço da página é o IPv4 que não é loopback, mais a porta dessa escuta. A descoberta abre um datagrama UDP até `192.0.2.1` e lê o endereço local. Não há pacote de aplicação. Sem IPv4 de casa, ou se o bind falhar, a página diz que o endereço não está disponível e o segredo continua visível. A janela sobe mesmo assim.
6. Na escuta da casa, `Authorization: Bearer` com o segredo atual responde `204` e corpo vazio. Ausente ou diferente responde `401` com a frase «Pedido recusado.», sem ecoar o valor. Qualquer caminho passa por essa conferência. A escuta não devolve HTML, pasta nem chave.
7. A comparação usa `secrets.compare_digest`. O log dessa escuta é método, caminho e status. O cabeçalho de autorização não entra na linha.
8. `GET /celular` mostra o estado. `GET /celular?acao=gerar` abre o diálogo. `POST /celular/gerar` troca o segredo. Cancelar volta sem trocar. O botão passa a ocupado no envio, no próprio documento. Copiar lê o campo só de leitura no navegador. O segredo já está na página da janela, que só existe em loopback.

## Risks / Trade-offs

- [A escuta em `0.0.0.0` alcança a rede da casa] → Sem o segredo a resposta é `401` e o corpo não leva pasta, chave nem segredo. A página fica só em loopback.
- [A porta `8765` já está ocupada] → A casa fica sem endereço, a página diz isso e a janela continua.
- [O datagrama não acha IPv4] → O mesmo aviso. O segredo ainda pode ser copiado para quando o túnel existir.
- [O desenho mostra o endereço sem porta] → A página inclui a porta. Sem ela o celular não alcança o processo.
- [O arquivo é texto no disco do usuário] → Fica fora do repositório, com modo `0600`. Cofre do sistema ficaria para outro ADR.

## Migration Plan

Não há arquivo anterior. A primeira subida cria `phone-secret.json`. Encerrar fecha a janela e a escuta da casa. Não existe passo de rollback de dado.

## Open Questions

Nenhuma. A porta, o cabeçalho e o arquivo ficam decididos acima.
