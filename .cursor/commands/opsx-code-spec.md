---
name: /opsx-code-spec
id: opsx-code-spec
category: Workflow
description: Spec de código com paths reais, depois do propose e antes do apply
---

Gerar `code-spec.md` na change. Descreve o código que já existe e o que o `/opsx-apply` pode alterar. Não implementa. Não faz push.

Corre depois de `/opsx-propose` e antes de `/opsx-apply`. Não substitui `proposal.md`, `design.md`, `specs/` nem `tasks.md`.

|        |                                        |
| ------ | -------------------------------------- |
| Modelo | `docs/TEMPLATE-CODE-SPEC.md`           |
| Saída  | `openspec/changes/<nome>/code-spec.md` |

**Invocação:** `/opsx-code-spec` · `/opsx-code-spec fundacao`

## Passos

### 1. Change

Inferir do argumento ou do contexto. Se ambíguo, perguntar. Anunciar: `Using change: <nome>`.

Ler `proposal.md`, `design.md`, `tasks.md`, as specs da change, `docs/CONVENCOES-APP.md` e os ADR. Sem change, abortar.

### 2. Ler o código

Abrir arquivos reais em `src/` e `tests/`. Não citar caminho sem abrir. Sem evidência, escrever `TBD`. Não inventar linha, diff ou API.

Se `src/` ainda não existe, a secção de código atual diz isso e o `TBD` lista o que o apply vai criar.

### 3. Gravar

Preencher o modelo. Cada cenário WHEN/THEN da spec ganha uma linha de teste. Se o arquivo já existir, atualizar. Não apagar `TBD` que ainda vale.

### 4. GitHub

Não cria issue. Não altera o checklist. O `/opsx-fluxo` é quem commita e envia este arquivo.

## Saída

```
## opsx-code-spec

| Campo | Valor |
| --- | --- |
| Change | `<nome>` |
| Spec | `openspec/changes/<nome>/code-spec.md` |
| Paths lidos | N |
| TBD | lista curta ou nenhum |
```

## Guardrails

- Não implementar, não commitar, não fazer push
- Apply não começa enquanto houver `TBD` que bloqueie arquivo ou teste
