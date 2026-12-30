# avisos-do-tunel

## Por quê

No cartão Túnel, **Verificar cloudflared** não mostra nada quando está tudo certo, e o cartão diz "Ligado" antes de o endereço funcionar. A Cloudflare devolve o endereço em segundos, mas o nome pode levar minutos para existir na internet. Nesse intervalo o celular falha e a pessoa liga de novo, o que recomeça a espera.

## O que muda

- O resultado de cada clique aparece dentro do cartão, logo acima dos botões.
- Depois de ligar, o guia confere por fora se o endereço já responde. Até lá o cartão diz **Preparando**. Depois diz que está pronto e oferece copiar.
- Ligar espera a resposta do cloudflared pelo tempo que ele tem, sem dizer que o guia caiu.

## Capacidades

- Muda: `tunel`.

## Fora desta change

- O texto do app quando o endereço ainda não está pronto.
