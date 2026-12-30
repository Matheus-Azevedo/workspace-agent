## Context

Hoje a pergunta com alternativas vive em `questions.py`: `Questions.ask` cria a pergunta de um agente e a ferramenta da run espera `Question.wait()` sem prazo (`sdk_run.py:240`). O editor mostra o cartão e responde por `Runs._answer`, que olha a conversa em foco (`runs.py:914-930`). O celular só tem as nove rotas de `FoldersClient`, e nenhuma delas fala de pergunta. O app tem a change `pergunta-na-conversa` esperando o formato.

A parte de skills desta change foi feita na `revisao-e-melhorias` (task 13.1, `tests/test_melhorias.py::test_13_1_run_skills_respect_disabled_and_personal`): a run recebe as skills ligadas por `read_skill`, lidas de `skills.json` a cada envio. Depois da `espacos`, esse `skills.json` é o do espaço.

A `espacos` (#24) já está no código: o celular fala com o guia, e o guia encaminha `/runs/{agentId}/…` ao runtime dono do agente.

## Goals / Non-Goals

**Goals:**

- O celular vê a pergunta pendente de uma conversa e responde, e a run segue.
- A mesma pergunta, respondida de um lado, deixa de pedir resposta do outro.

**Non-Goals:**

- Os itens de Non-goals da `proposal.md`.

## Decisions

### D1. Duas rotas novas, as nove de hoje intactas

`GET /runs/{agentId}/pergunta` e `POST /runs/{agentId}/pergunta`, na escuta do espaço (`/celular/runs/{agentId}/pergunta` atrás do guia, com a credencial interna). O guia encaminha as duas pelo índice agente → espaço, como as outras rotas `/runs/{agentId}/…`; o requisito «Encaminhar ao espaço» da `espacos` ganha as duas (delta `guia`). Não se usa uma linha nova no fio de `GET /runs/{a}/{r}`: o app de hoje leria uma linha que não conhece.

Alternativa recusada: um campo `question` na resposta de `GET /runs/{a}/{r}`. Mudaria uma rota que o app de hoje já lê.

### D2. Formato

`GET` devolve 200 com:

```json
{
  "id": "pergunta-3",
  "title": "Antes de seguir",
  "questions": [{ "prompt": "Qual banco?", "options": ["Postgres", "SQLite"], "multiple": false }]
}
```

ou 204 sem corpo quando não há pergunta pendente. Agente desconhecido: 404 «Essa run não existe.», como as rotas irmãs.

`POST` recebe `{"id": "pergunta-3", "answers": ["SQLite"]}` ou `{"id": "pergunta-3", "skip": true}`. Uma resposta por pergunta, na ordem; com `multiple`, as opções vêm juntas no texto da resposta, separadas por vírgula. Respostas: 200 aceita; 409 «Essa pergunta já foi respondida.» quando o `id` não é mais o pendente; 400 quando falta resposta.

O `id` vem de `Question.id`, que já existe. Ele evita que uma escolha atrasada responda uma pergunta nova.

### D3. Uma pergunta, dois lados

`Questions` passa a ter `answer_by_id(agent_id, id, answers)` e `skip_by_id(agent_id, id)`, sem depender do foco. O editor continua por `_answer`. O primeiro que responder resolve a pergunta; o segundo recebe 409 (celular) ou vê o cartão fechado (editor). `Runs` registra no fio a pergunta e a resposta como hoje (`_record_question`), com a marca `phone` nos dados da linha. O estado continua `answered` ou `skipped`, que o chat já desenha, e o cartão respondido diz «Respondida pelo celular» ou «Pulada pelo celular».

### D4. Só a run do Cursor

A run do Cursor pergunta pela ferramenta `ask_question` do processo, que passa por `Questions.ask`. O provedor `claude` saiu (ADR-008). No espaço com a extensão, a pergunta fica na janela dela: `GET` responde 204 e `POST`, 409 de só leitura.

### D5. O que não entra no log

Logs registra «pergunta respondida pelo celular» ou «pulada», sem o texto da pergunta, das opções ou da resposta, e sem segredo nem credencial.

## Risks / Trade-offs

- O app de hoje não mostra a pergunta → a run continua esperando, como hoje; a `pergunta-na-conversa` resolve. Esta change não inventa resposta.
- Resposta do celular e do editor ao mesmo tempo → o `id` e o lock de `Questions` deixam só uma valer.
- Espaço fechado com run esperando pergunta → o runtime não desce por ociosidade com run em curso (D8 da `espacos`), então a pergunta continua lá.

## Migration Plan

Nada migra. As rotas novas só respondem a quem as chamar.

## Open Questions

- Nenhuma. O formato fica como em D2, e a `pergunta-na-conversa` do app usa esse formato.
