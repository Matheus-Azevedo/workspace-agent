# Modelo — spec de código

Vai para `openspec/changes/<nome>/code-spec.md` depois da proposta e antes de implementar. Não substitui `proposal.md`, `design.md`, `specs/` nem `tasks.md`.

Só caminhos lidos nesta sessão. Sem evidência, escrever `TBD`. Sem inventar linha, diff ou API.

```markdown
# Code spec — `<change>`

Rastreio: RF-… / tasks `N.M`

## 1. Código atual (lido)

- `path` — o que faz hoje (1 linha)

## 2. ANTES / DEPOIS

Só trechos lidos ou `TBD`.

**ANTES (`path`):** o que existe
**DEPOIS:** o que muda (intenção, não patch completo)

## 3. Arquivos impactados

| Path                 | Alteração              |
| -------------------- | ---------------------- |
| `src/…` ou `tests/…` | criar / editar — o quê |

## 4. Testes

Obrigatório se a change tocar `src/`. Uma linha por tarefa de teste. Só docs → `n/a`.

| Task | Setup | Ação | Esperado |
| ---- | ----- | ---- | -------- |
| 5.1  | …     | …    | …        |

## 5. Riscos

- risco → mitigação

## 6. TBD

- o que falta ler ou decidir antes de implementar
```
