# claude-no-celular

## Por quê

Pelo celular, um espaço Cursor faz tudo e um espaço Claude só mostra a conversa. A pessoa quer começar, continuar, responder e parar também no Claude. A `claude-extensao` deixou isso para depois, à espera de um teste com o programa oficial. O teste foi feito em 30/12/2026 e está em `design.md`.

## O que muda

- Num espaço Claude, o celular começa conversa, envia mensagem, responde pergunta, permite ou nega uma ação e para a run.
- Vale para conversa fechada e para conversa aberta no computador. Na aberta, o que o celular faz aparece na janela, e o contrário também.
- Entra a permissão no contrato do celular: o Claude pede licença antes de certas ações, e hoje o app não tem como mostrar isso.
- A função vem desligada. A pessoa liga em Início → Celular, depois de ler o aviso. Desligada, tudo fica como está.

## Capacidades

- Nova: `claude-no-celular`.
- Mudam no arquivamento: `claude-extensao` e `pergunta`, que hoje dizem «só leitura».

## Fora desta change

- As telas do app: change própria no `cloud-agent`, com o desenho aprovado aqui.
- «Permitir sempre» pelo celular. Cada toque vale para uma ação só.
- Escolher o modelo ou o modo de permissão pelo celular, enviar imagem e usar comandos com `/`.
- Login, chave ou credencial da Anthropic: continuam só na extensão.
- Usar o Remote Control ou mexer no pareamento dele.
