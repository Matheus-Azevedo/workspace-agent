---
name: /opsx-review
id: opsx-review
category: Workflow
description: Review da change em tabela, sem editar código
---

Revisar uma change já implementada. Não modifica código, não marca `tasks.md`, não commita, não faz push, não abre o navegador.

## Input

| Invocação               | Ação                                       |
| ----------------------- | ------------------------------------------ |
| `/opsx-review fundacao` | A change inteira                           |
| `/opsx-review`          | Inferir da conversa. Se ambíguo, perguntar |

Anunciar: `Using change: <nome>`.

## Passos

### 1. Ler

Sem inventar, abrir:

- `proposal.md`, `design.md`, `tasks.md`, `code-spec.md`, `alteracoes.md` se existir
- specs em `openspec/changes/<nome>/specs/`
- `docs/CONVENCOES-APP.md` e os ADR citados no design
- o diff de `src/` e `tests/`
- os testes ligados aos cenários

Não citar caminho sem abrir o arquivo. `code-spec.md` ausente vira ❌ na linha correspondente.

### 2. Julgar

Cada linha da tabela recebe um estado:

| Ícone | Estado     | Quando                                              |
| ----- | ---------- | --------------------------------------------------- |
| ✅    | Completo   | O item está feito e coerente com a spec             |
| ⚠️    | Parcial    | Existe, mas falta um pedaço                         |
| ❌    | Incompleto | A spec exige e o código ou a documentação não cobre |
| ⏸️    | Aguardando | Só a linha do teste manual, até a palavra `testar`  |

`❌` em documentação impede `testar`. `⚠️` permite `testar`. O resumo diz o que ficou parcial.

## Saída

Texto solto, em português, nesta ordem: uma frase de conclusão, a tabela, um resumo de uma a três frases.

```
## Review <nome>

| Item | Status | Observação |
| --- | --- | --- |
| Cenário da spec coberto pelo código | ✅ Completo | |
| Teste do cenário existe e passou | ✅ Completo | |
| Camada certa | ✅ Completo | domínio sem SDK, sem rede e sem segredo |
| Paths do code-spec batem com os arquivos | ✅ Completo | |
| Documentação da change igual ao código | ✅ Completo | |
| Alteração durante a construção anotada | ✅ Completo | sem alteração, ou `alteracoes.md` e comentário na issue |
| Caderno atualizado, se a decisão mudou | ✅ Completo | |
| Issue sincronizada | ✅ Completo | |
| Teste pytest | ⏸️ Aguardando | só começa com `testar` |

**Resumo:** ...
```

Não duplicar a tabela. Não colocar a tabela dentro de bloco de código.

## Guardrails

- Não editar arquivo
- Não marcar checkbox
- Não rodar pytest e não abrir o navegador
- Não commitar e não fazer push
