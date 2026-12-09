## Context

A janela em `127.0.0.1` tem Configurações e Logs. `GET /` é Configurações e a spec `processo` proíbe campo de prompt. O fio da run já existe no processo. O app lê isso com o segredo. A escolha do modelo está em `model.json`. Os comandos `/` já são lidos da pasta e de `~/.cursor/commands/`.

O Cursor desta máquina é usado como agente que altera a pasta. Das 768 conversas gravadas, 713 estão em modo agente e 55 em modo chat. 402 alteraram arquivo. A fila está em `steer`. Os comandos recentes são os de Git, Jira, browser, Postman e revisão. As skills recentes são notas de reunião, Bugbot, engenharia reversa, sprint e grill-me. Tab, modo plano e worktree não aparecem nesse uso.

A pessoa pediu para documentar essa passagem, não para implementar.

## Goals / Non-Goals

**Goals:**

- A janela abre na conversa e desenha o fio que o processo já guarda.
- O compositor envia, conduz a run em curso e para.
- O modelo e o `/` são os mesmos que o app já usa, inclusive os comandos que a pessoa dispara no Cursor.

**Non-Goals:**

- Implementar antes de a pessoa pedir.
- Tab, modo plano, worktree, agente de nuvem e o chat já aberto no editor.
- Carregar skills ou desenhar a pergunta. Isso fica em `skills-na-run`.
- Retomar depois de encerrar. Isso fica em `retomar-conversa`.
- Colocar o segredo do celular no HTML.
- Inventar um subagente que o SDK local não oferece.

## Decisions

1. A conversa é página de loopback. O domínio continua sem socket e sem segredo. O adaptador da janela lê o quadro da run, grava o modelo e cria, conduz ou cancela pelo mesmo porto que o app usa por dentro. O HTML não leva chave nem segredo.
2. `GET /` passa a ser a conversa. Configurações vão para `/configuracoes`. Logs ficam em `/logs`. A marca aponta para a conversa.
3. A disposição segue o chat do editor: lista à esquerda, fio no centro, compositor embaixo. A pintura é a de `docs/design`, com uma página `conversa.html`. Não se copia tema nem desenho do editor.
4. Uma mensagem com a run em curso conduz essa run (`steer`). Parar continua cancelando. Uma conversa nova exige uma pasta cadastrada. A seguinte, no mesmo agente, não pede a pasta de novo.
5. O compositor mostra a escolha já gravada e grava no mesmo arquivo. O menu `/` lista nome e descrição, sem o corpo. O envio expande no processo, como a run já faz. Os comandos de browser, Postman e Jira entram nessa lista porque o arquivo existe na pasta. O conector de cada um não entra nesta change. O code-spec, quando a implementação for pedida, diz qual ferramenta o processo já alcança e qual falta.
6. Subagentes Bugbot, explore e propósito geral ficam no mapa porque o Cursor desta conta os disparou. A implementação só os traz se o SDK local expuser o mesmo recurso. Até lá, a revisão que a pessoa usa segue o comando `/code-review` e a skill de Bugbot, quando `skills-na-run` carregar a skill.

## Risks / Trade-offs

- [A raiz deixa de ser Configurações] → os testes passam a esperar a conversa em `/` e as pastas em `/configuracoes`. Chave, celular e túnel não mudam de endereço.
- [Conduzir uma run em curso pode não existir no SDK local] → o code-spec confirma o método antes de a tela prometer `steer`. Se não houver, a tela só envia com a run parada e para a que está em curso.
- [Comando listado sem a ferramenta que ele chama] → a página mostra o nome. A run responde a falta. Esta change não instala browser, Postman nem Jira.
- [A conversa some quando a janela fecha] → a retomada continua em `retomar-conversa`.

## Migration Plan

Nada migra no disco. A escolha de modelo já gravada aparece no compositor. Rollback é devolver `GET /` para Configurações e tirar a aba Conversas.

## Open Questions

- A pessoa ainda não pediu para implementar.
- O SDK local aceita conduzir a run em curso, ou a segunda mensagem só vale com a run parada?
- O SDK local cria subagente, ou a revisão fica só no comando e na skill?
- Quais dos comandos de browser, Postman e Jira a run local já consegue cumprir com o que está nesta máquina?
