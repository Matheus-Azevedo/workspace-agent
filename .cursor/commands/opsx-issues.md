---
name: /opsx-issues
id: opsx-issues
category: Workflow
description: Sincronizar tasks.md do OpenSpec com uma Issue no GitHub público
---

Manter duas vistas da mesma checklist: `tasks.md` no git e uma Issue no repositório público. **Fonte:** `tasks.md`. A Issue é a vista para acompanhar.

**Não implementa código.** Não cria Issue em outro repositório. Sem push.

|           |                                                                                          |
| --------- | ---------------------------------------------------------------------------------------- |
| Repo      | `Matheus-Azevedo/workspace-agent`                                                        |
| Uma Issue | por change OpenSpec                                                                      |
| Ponte     | primeira linha de `tasks.md`: `<!-- github-issue: Matheus-Azevedo/workspace-agent#N -->` |

**Invocação:** `/opsx-issues` · `/opsx-issues <nome>` · `/opsx-issues pull <nome>`

Sem verbo: **sync** (empurra `tasks.md` → Issue; cria se não existir).

| Verbo           | Efeito                                                          |
| --------------- | --------------------------------------------------------------- |
| `sync` (omisso) | Cria ou atualiza o corpo da Issue a partir de `tasks.md`        |
| `pull`          | Traz `[x]` da Issue para `tasks.md` (nunca desmarca no arquivo) |
| `close`         | Fecha a Issue (usado pelo `/opsx-archive`)                      |

Outros comandos chamam este fluxo. Não reinventar `gh` neles:

- `/opsx-propose` → `sync` depois de gravar `tasks.md`
- `/opsx-apply` → `sync` ao pausar ou terminar
- `/opsx-update` → `sync` se `tasks.md` mudou
- `/opsx-archive` → `sync` e depois `close`, antes de mover a pasta

## Passos

### 1. Change

Inferir do argumento ou do contexto. Se ambíguo: `openspec list --json` e perguntar. Anunciar: `Using change: <name>`.

`tasks.md` em `openspec/changes/<name>/tasks.md` (ou o `changeRoot` do `openspec status`). Sem arquivo → abortar.

### 2. Achar a Issue

1. Comentário `<!-- github-issue: Matheus-Azevedo/workspace-agent#N -->` no `tasks.md`
2. Senão: `gh -R Matheus-Azevedo/workspace-agent issue list --state all --search "<name> in:title"`
3. Nada encontrado + `sync` → criar
4. Nada encontrado + `pull`/`close` → abortar com o que falta

### 3. Título e label

Se a issue já existe, não mudar o título. Os títulos `01 — fundacao`, `02 — projeto-pastas` e os seguintes ficam como estão.

Se for criar, o título é `NN — <slug> — <resumo>`, com o slug da change no meio, para a busca por nome continuar achando a issue.

Label da change em execução: `openspec`. Criar se faltar: `gh -R Matheus-Azevedo/workspace-agent label create openspec --force`. Só neste repositório. Não remover a label `planejada` enquanto a spec não existir. Quando o `tasks.md` passar a ser o corpo, trocar `planejada` por `openspec`.

Comentário na issue não entra no corpo. O corpo é só o `tasks.md`. Anotação de mudança durante a construção é comentário, feito pelo `/opsx-fluxo`.

### 4. Corpo da Issue

```markdown
Fonte: `openspec/changes/<name>/tasks.md`

Change: `<name>`

<conteúdo de tasks.md sem a linha <!-- github-issue: ... -->>
```

`gh -R Matheus-Azevedo/workspace-agent issue create` ou `issue edit N --body`. Depois de criar, gravar a ponte no topo de `tasks.md` se ainda não existir.

### 5. `pull`

Para cada item `- [ ]` / `- [x]`, casar pelo id `N.M` (ex. `2.2`). Se a Issue tem `[x]` e o arquivo `[ ]` → marcar `[x]` no `tasks.md`. Não apagar tarefas que só existem num dos lados. Reportar o desvio.

### 6. `close`

`gh -R Matheus-Azevedo/workspace-agent issue close N --comment "Change <name> arquivada."`

Não falhar o archive se `gh` falhar. Avisar.

### 7. Falha `gh`

Não bloquear propose, apply, update nem archive. Dizer o URL ou o erro numa linha. A pessoa pode repetir `/opsx-issues`.

## Saída

```
## opsx-issues

| Campo | Valor |
| --- | --- |
| Change | `<name>` |
| Ação | sync / pull / close |
| Issue | https://github.com/Matheus-Azevedo/workspace-agent/issues/N |
| Checkboxes | N/M |
```

## Guardrails

- Só `Matheus-Azevedo/workspace-agent`
- `tasks.md` manda; a Issue espelha
- `pull` só promove `[x]`, não desmarca
- Sem `git add -A`, sem push
- Issue sem change (caderno, decisão) não passa por este comando
