# Segurança

## Avisar sobre uma falha

Use [Report a vulnerability](https://github.com/Matheus-Azevedo/workspace-agent/security/advisories/new), que é privado. Não abra issue pública e não mande chave, segredo nem endereço de túnel. É um projeto de uma pessoa: a resposta pode levar alguns dias. Só a versão atual de `main` recebe correção.

## O que o projeto protege

- **Chave da conta.** Fica em `~/.local/share/workspace-agent/accounts.json`, com permissão `0600`. Não vai ao celular, à tela nem aos Logs.
- **Conta do Claude.** O login é da extensão Claude Code. Este projeto não lê nem guarda essa credencial, nem com «Claude pelo celular» ligado.
- **Celular.** Todo pedido precisa do segredo gerado no computador. No Wi-Fi, o app só manda o segredo por HTTPS e depois de o computador provar que o conhece ([ADR-009](docs/adr/ADR-009-wifi-cifrado.md)).
- **Logs.** Não trazem chave, segredo, endereço do túnel nem o texto do pedido.

## O que ele não protege

- **O agente roda comandos com a sua permissão.** Quem tem o segredo do celular consegue pedir isso ao agente. Num espaço Claude isso só vale com «Claude pelo celular» ligado, e ele vem desligado. Trate o segredo como uma senha do computador.
- **O editor abre o que você mandar.** Abra só projetos em que confia. No Ubuntu, sem o perfil que o instalador grava, ele pode abrir sem a sandbox do Electron.
- **Na instalação pelo código, o editor roda em modo de desenvolvimento**, com portas de depuração em `127.0.0.1` que outros programas deste computador alcançam. A versão pronta não abre essas portas.
- **O guia escuta a rede local na porta 8765.** Em rede que não é sua, prefira o cabo.
- **O túnel passa pela Cloudflare**, que consegue ver o conteúdo. Desligue quando não usar.
- **O `cloudflared` instalado pela tela** vem do endereço oficial por HTTPS, sem conferência de assinatura.
- **Outro programa rodando com o seu usuário** lê os mesmos arquivos que este projeto.

Se o segredo vazar, gere outro na página Celular do Início: o anterior deixa de valer na hora. Se a chave da conta vazar, troque-a no painel do Cursor.
