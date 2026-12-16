<!-- github-issue: Matheus-Azevedo/workspace-agent#12 -->

## 1. Skills ligadas

- [x] 1.1 Feita pela `revisao-e-melhorias` (task 13.1, requisito «Skills ligadas na run do chat», teste `tests/test_melhorias.py::test_13_1_run_skills_respect_disabled_and_personal`). Sai desta change; o requisito e o delta `skills` foram retirados em 2026-12-16.

## 2. Antes do código

- [ ] 2.1 Depois do arquivamento da `espacos` (#24), reler `questions.py`, `runs.py` (`_answer`, `_record_question`), `sdk_run.py` (`ask_question`), `http.py` e o encaminhamento do guia, e gerar o `code-spec.md` com um teste por cenário das specs `pergunta` e `guia`.

## 3. Pergunta para o celular

- [ ] 3.1 `Questions`: responder e pular pelo `id` da pergunta e pelo agente, sem depender da conversa em foco; o primeiro que responder vale. Cobre o requisito Uma pergunta para os dois lados, com os testes dos cenários Editor primeiro e Celular primeiro.
- [ ] 3.2 `GET /runs/{agentId}/pergunta` na escuta do espaço: 200 com `id`, `title` e `questions` (`prompt`, `options`, `multiple`) da pergunta pendente, 204 sem pergunta, 404 para agente desconhecido. Cobre o requisito Pergunta pendente pelo celular, com os testes dos cenários Pergunta pendente, Sem pergunta e Agente desconhecido.
- [ ] 3.3 `POST /runs/{agentId}/pergunta`: `answers` ou `skip`, com 200, 409 para `id` que não é mais o pendente e 400 quando falta resposta; a run recebe a resposta como se viesse do editor e o fio registra que veio do celular. Cobre o requisito Resposta pelo celular, com os testes dos cenários A pessoa escolhe uma opção, Pular, Resposta atrasada e Resposta incompleta.
- [ ] 3.4 O guia encaminha as duas rotas ao runtime dono do agente, com a credencial interna; sem o segredo, 401. Cobre o requisito Encaminhar ao espaço (delta `guia`), com os testes dos cenários Pergunta pelo agente e Sem segredo.
- [ ] 3.5 Logs: «pergunta respondida pelo celular» ou «pulada», sem o texto da pergunta, das opções ou da resposta. Cobre o cenário Log sem o texto.
- [ ] 3.6 Pergunta do Claude: depois da `claude-na-run`, `AskUserQuestion` passa pelo mesmo `Questions` e as rotas respondem igual. Cobre o cenário Run do Claude; se a `claude-na-run` ainda não estiver no código, a task espera por ela.

## 4. Caderno

- [ ] 4.1 Quando a implementação for pedida, registrar na visão e nos requisitos que a pergunta chega ao celular por `GET`/`POST /runs/{agentId}/pergunta` e que a tela das opções é do app (`pergunta-na-conversa`, no `../cloud-agent`, que este repositório não altera).
