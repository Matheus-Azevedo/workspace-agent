> Esta change não se implementa. A superfície deixou de ser a janela pequena. O produto é o editor de código integrado ao app do celular. O chat não entra em `GET /`. O texto abaixo fica como registro do que foi pedido antes dessa decisão.

## Why

A pessoa pediu para a janela evoluir na direção do Cursor, com o mesmo arranjo e só as funções que ela usa lá. O uso gravado neste computador mostra um agente que altera a pasta, comandos `/`, skills e a escolha do modelo. A janela hoje não dirige esse agente. RF-003, RF-004 e RF-005 já cobrem a run. RF-001 e a spec `processo` ainda proíbem campo de prompt. RNF-003 continua: esta janela não lê o chat já aberto no editor.

## What Changes

A conta abaixo usa o que está gravado no Cursor desta máquina: 768 conversas, das quais 713 em modo agente e 55 em modo chat; 402 alteraram arquivo. O código commitado vem do agente (327548 linhas) e quase não vem do Tab (279) nem da digitação (85). A fila de mensagem está em `steer`. Os comandos e as skills são os usados por último, do mais recente ao mais antigo.

| Uso no Cursor                                                                                                                                                                                                                           | Nesta janela                                                                  | Onde já está                                                               |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Agente que lê a pasta e altera arquivo                                                                                                                                                                                                  | Entra. É a run local, agora na janela                                         | A run já altera a pasta. A janela não mostra                               |
| Mandar outra instrução com a run em curso (`steer`)                                                                                                                                                                                     | Entra, no compositor                                                          | A janela não tem campo. O app para a run, não conduz                       |
| Parar a run                                                                                                                                                                                                                             | Entra, no compositor                                                          | O app já para                                                              |
| Modelo da conta. O que mais gerou código foi Grok 4.7, depois Composer 2.5, Claude Sonnet 5.5 e Claude Opus 5.5                                                                                                                         | Entra, no compositor, a mesma escolha gravada                                 | O app grava em `model.json`                                                |
| Comandos usados: conflito de merge, commit, validar implementação, task no Jira, preparar PR, investigar bug, verificar deploy, spec no Jira, fechar task, verificar no browser, PRs de destino, cenários no Postman, revisão de código | Entra. O `/` lista o comando da pasta e o de `~/.cursor/commands/`            | A run já expande o arquivo. O app já lista o nome                          |
| Skills usadas: notas de reunião para o Jira, Bugbot, engenharia reversa, painel de sprint, grill-me                                                                                                                                     | A run carrega a skill. A pergunta com opções aparece na janela quando existir | `openspec/changes/archive/2026-12-30-skills-na-run/`, sem implementar aqui |
| Subagentes que esta conta disparou: Bugbot (26), explore (18), propósito geral (9)                                                                                                                                                      | Fica anotado. Só entra se o SDK local tiver o mesmo recurso                   | Ainda não há                                                               |
| Conversa que sobrevive ao fechar a janela                                                                                                                                                                                               | Continua na change já aberta                                                  | `openspec/changes/retomar-conversa/`                                       |
| Tab, modo plano, worktree e agente de nuvem                                                                                                                                                                                             | Ficam de fora. O uso local não mostra esses caminhos                          | Fora                                                                       |
| Chat já aberto no editor                                                                                                                                                                                                                | Não é importado                                                               | RNF-003                                                                    |

- A janela abre na conversa, no arranjo do chat do editor: conversas de um lado, fio no centro, compositor embaixo.
- A pintura continua a desta janela, em `docs/design`. Não se copia o tema nem o desenho do editor.
- Comandos de browser, Postman e Jira passam a estar no `/`. O conector que cada um chama fica para o code-spec, quando a implementação for pedida. Esta change não finge que o processo já fala com esses serviços.

## Capabilities

### New Capabilities

- `conversa`: a janela lista as conversas deste processo, mostra o fio, envia, conduz a run em curso e para. O compositor usa o modelo gravado e os comandos `/`.

### Modified Capabilities

- `processo`: a página deixa de ser só Configurações e Logs. A raiz abre a conversa e essa tela tem campo de prompt. Configurações continua sem campo de prompt.

## Impact

- A página em `127.0.0.1` ganha a tela de conversa. A run, o modelo e os comandos que o app já usa servem a mesma tela. Sem biblioteca nova.
- Skills, pergunta com opções e retomada depois de encerrar continuam nas changes já abertas.
- `docs/design` ganha a página da conversa quando a implementação for pedida.
- Caderno: a visão deixa de dizer que a janela não dirige a run, quando esta change for implementada.

## Non-goals

- Não implementar enquanto a pessoa não pedir.
- Não trazer Tab, modo plano, worktree nem o agente de nuvem.
- Não ler nem mostrar a conversa aberta no editor. Não implementar Remote Control.
- Não criar outra escolha de modelo. A janela lê e grava a mesma escolha do app.
- Não carregar skills nem desenhar a pergunta com opções. Isso permanece em `skills-na-run`.
- Não fazer a conversa sobreviver ao encerramento. Isso permanece em `retomar-conversa`.
- Não prometer subagente enquanto o SDK local não tiver o recurso.
- Não gravar o prompt, a chave nem o segredo na aba Logs.
