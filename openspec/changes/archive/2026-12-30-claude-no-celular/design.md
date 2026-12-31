# Desenho

## O que foi testado (30/12/2026, extensão 2.1.358)

| Ação               | Conversa fechada, processo nosso | Conversa aberta, pela ponte        |
| ------------------ | -------------------------------- | ---------------------------------- |
| Começar            | sim                              | não se aplica                      |
| Continuar          | sim, e lembrou do que foi dito   | sim, aparece na janela             |
| Permitir           | sim                              | sim, o cartão da janela fecha      |
| Negar              | sim (teste automático)           | sim, a janela mostra «Declined»    |
| Responder pergunta | sim                              | sim, a janela mostra a resposta    |
| Parar              | sim                              | sim, a janela mostra «Interrupted» |

Os testes usaram o binário que vem na extensão, sem mudança, e o login que a pessoa fez nela.

## Decisões

1. **Dois caminhos, um dono por conversa.** Conversa aberta na janela: o pedido passa pela ponte e chega ao processo que a extensão já abriu. Conversa fechada ou nova: o runtime do espaço abre o binário da extensão com `--input-format stream-json`, `--output-format stream-json` e `--resume` ou `--session-id`. Dois processos na mesma conversa misturam as mensagens, segundo a documentação; por isso o runtime confere `sessions/<pid>.json` antes de abrir e recusa quando a conversa está em outro processo que não passa pela ponte.
2. **Ponte.** `claudeCode.claudeProcessWrapper` é uma configuração da extensão: ela chama o programa indicado e passa o binário e os argumentos. A ponte repassa cada linha sem mudar nada e aceita as do runtime por um socket Unix `0600` na pasta do espaço. Ela não registra conteúdo. Se o runtime cair, a conversa na janela segue.
3. **Primeira resposta vale.** Respondida no celular, a ponte manda a resposta ao Claude e um `control_cancel_request` à extensão, que fecha o cartão. Respondida na janela, o pedido some do celular, e uma resposta atrasada recebe `409`.
4. **A pessoa abre depois a conversa que o celular começou.** O runtime encerra o processo dele quando a run termina, para a janela poder abrir a conversa. Com a run em curso, a janela pode abrir a mesma conversa. Medido em 30/12/2026: ela mostra o que foi dito até ali e não acompanha o resto, e o Claude dela não sabe do que veio depois. O celular responde e para a run dele normalmente; terminada a run, um envio novo recebe `409` até a conversa ser fechada e aberta de novo na janela.
5. **Permissão no contrato.** `GET /runs/{agentId}/permissao` responde `200` com `id`, `title`, `where` e `preview`, ou `204`. `POST` recebe `{"id", "allow": true|false}`. É rota separada da pergunta para um app antigo não mostrar um cartão errado. O `preview` tem tamanho limitado, passa pela limpeza de segredo e diz quando foi cortado.
6. **Só esta ação.** Permitir devolve ao Claude a entrada que ele mandou, sem as sugestões de «sempre permitir». As regras que a pessoa já tem na conta continuam valendo.
7. **Desligado de fábrica.** O interruptor fica na página Celular e vale para a máquina. Desligado, o runtime não abre o Claude, a janela abre sem a ponte e o celular recebe o `409` de hoje. A mudança vale para um espaço aberto depois de fechar e abrir.
8. **Sem credencial.** O app não lê `.credentials.json`, não faz login e não troca o binário. Sem login na extensão, o celular recebe a frase que manda entrar pelo computador.

## Regras da Anthropic

A [página de uso](https://code.claude.com/docs/en/legal-and-compliance) permite que a pessoa entre com o próprio plano no Claude Code sem alteração, e proíbe que terceiros encaminhem pedidos pelo plano dos usuários deles. Ela não diz em qual caso cai um programa aberto que cada um instala no próprio computador. Por isso a função vem desligada, com aviso. Antes de divulgá-la, o dono pergunta à Anthropic.

## Riscos

- [O protocolo `stream-json` da extensão muda sem aviso] → a ponte repassa o que não conhece; o envio pelo celular falha com uma frase, e a janela continua.
- [Uma ponte com defeito impediria o Claude de abrir na janela] → ela é pequena e sem dependência, e desligar o interruptor volta ao caminho de hoje.
- [Quem tem o segredo do celular passa a rodar comandos também pelo Claude] → é o que já vale no Cursor; o aviso ao ligar diz isso.
- [Pasta ainda sem confiança no Claude Code] → a conversa não começa pelo celular, e a frase manda confiar pelo computador.
