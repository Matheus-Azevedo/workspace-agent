---
name: /opsx-fluxo
id: opsx-fluxo
category: Workflow
description: Fluxo completo da change, com review, pausa para o pytest e documentação no GitHub
---

Correr uma change do Remote-Agent Máquina do propose até o archive, com duas paradas. Não inventar outro fluxo. Cada passo lê o comando correspondente em `.cursor/commands/`.

| Passo          | Comando                                                       |
| -------------- | ------------------------------------------------------------- |
| Propor         | `/opsx-propose`                                               |
| Spec de código | `/opsx-code-spec`                                             |
| Implementar    | `/opsx-apply`                                                 |
| Checklist      | `/opsx-issues`                                                |
| Review         | `/opsx-review`                                                |
| Teste manual   | `pytest`, só depois de `testar`                               |
| Fechar         | commit do código e `/opsx-archive`, só depois de `prosseguir` |

Ler `docs/CONVENCOES-APP.md` no início. Ler também `docs/01-visao-e-escopo.md` e `docs/design/README.md`: eles dizem o que a última implementação deixou no código.

## Input

| Invocação              | Ação                                                                                 |
| ---------------------- | ------------------------------------------------------------------------------------ |
| `/opsx-fluxo fundacao` | Parte 1 dessa change                                                                 |
| `/opsx-fluxo`          | Se a parte 1 desta conversa já acabou, não recomeçar. Pedir `testar` ou `prosseguir` |
| `testar`               | `pytest` da change anunciada                                                         |
| `prosseguir`           | Commit do código e archive                                                           |

`ok`, `lgtm` e `pode` não autorizam `testar` nem `prosseguir`.

Sem nome e sem change na conversa, perguntar. Anunciar: `Using change: <nome>`.

## Parte 1 — propor, implementar, revisar

Nesta ordem, sem pular:

1. `/opsx-propose <nome>`, se a pasta da change ainda não existir. Se existir, seguir.
2. `/opsx-code-spec`. Se houver `TBD` que bloqueie arquivo ou teste, parar.
3. `/opsx-apply`.
4. Durante o apply, se o código precisar divergir da spec, parar e anotar antes de continuar. Ver «Anotação».
5. Atualizar a documentação para o que o código passou a fazer. Ver «Documentação a cada implementação».
6. `/opsx-issues` sync.
7. Enviar a documentação. Ver «Documentação no GitHub».
8. `/opsx-review`.

**Parar.** Não abrir o navegador. Não commitar código. Não arquivar.

Dizer, em português e fora de bloco de código:

- a change e o link da issue
- que a review terminou
- que `❌` em documentação impede `testar`
- que a palavra `testar` roda o pytest
- que ajustes podem ser feitos antes, e cada ajuste repete a anotação

## Anotação

Quando a construção mudar o que estava escrito:

1. Acrescentar em `openspec/changes/<nome>/alteracoes.md` a data, o que mudou e por quê.
2. Atualizar `proposal.md`, `design.md`, `specs/` ou `tasks.md` para o código e a spec ficarem iguais.
3. Se a decisão do caderno mudou, atualizar o arquivo em `docs/` e, se for stack ou canal, um ADR.
4. Comentar na issue `Matheus-Azevedo/workspace-agent` o mesmo texto. O comentário não substitui o corpo. O corpo continua sendo o `tasks.md`, via `/opsx-issues`.
5. Commitar só `docs/` e `openspec/` e fazer push. Não incluir `src/` nem `tests/` nesse commit.

Sem `alteracoes.md` e sem o comentário, a review marca ❌ e o fluxo não chega no `testar`.

## Documentação a cada implementação

Depois do `/opsx-apply` e antes do `/opsx-issues`. Vale em toda implementação, também quando a spec não mudou.

1. Atualizar `docs/01-visao-e-escopo.md`, `docs/03-arquitetura-e-stack.md`, `docs/CONVENCOES-APP.md`, `docs/design/README.md` e `README.md` para o que esta change deixou no código.
2. Se a stack ou o canal mudou, atualizar o ADR.
3. Dizer o que ficou para as changes seguintes, pelo nome. Não descrever como feito o que o código não faz.
4. A «Anotação» continua obrigatória quando a construção diverge da spec. As duas andam juntas.
5. Esse texto entra no commit da «Documentação no GitHub».

A change seguinte lê esses arquivos no início e parte do que está escrito, sem refazer o que já está no código.

## Documentação no GitHub

Depois do propose, depois de cada implementação e depois de cada anotação:

1. Commitar `docs/` e `openspec/` com mensagem Conventional Commits em português. Se o próprio fluxo mudou, incluir `.cursor/commands/opsx-fluxo.md`.
2. `git push origin HEAD`.
3. Não usar `--force`. Não alterar `git config`. Não usar `git add -A`.

Esse push é só documentação. Código ainda não commitado fica de fora.

## Parte 2 — só depois de `testar`

Não usar o browser. Este programa não tem tela.

1. Rodar `pytest` quando `tests/` existir. Sem código de teste, parar e dizer que a change ainda não tem o que rodar.
2. Atualizar só a linha «Teste pytest» da tabela: ✅ Completo, ⚠️ Parcial ou ❌ Incompleto.
3. **Parar.** A palavra `prosseguir` é que fecha.

Se o código mudar depois do teste, anotar, revisar de novo e não tratar a mensagem como `prosseguir`.

## Parte 3 — só depois de `prosseguir`

Não repetir a parte 1.

1. Commitar `src/` e `tests/`. Não fazer push deste commit.
2. `/opsx-archive`. Isso sincroniza a spec e fecha a issue.
3. Commitar o que o archive moveu em `openspec/` e fazer push desse commit.

O push do archive envia a spec. O commit de código do passo 1 fica local, a menos que a pessoa peça para enviar.

Se `prosseguir` vier sem a parte 1 nesta conversa e a change já estiver implementada e revisada, confirmar o nome e correr só a parte 3.

## Guardrails

- Não juntar `testar` e `prosseguir` no mesmo turno
- Não rodar o pytest antes de `testar`
- Não fazer push de `src/` ou `tests/`
- Não arquivar com ❌ de documentação
- Falha do `gh` ou do push não apaga a anotação local. Dizer o erro numa linha
