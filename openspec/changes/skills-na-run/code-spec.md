# Code spec — `skills-na-run`

Rastreio: tasks 3.1 a 3.6. Caminhos relativos a `src/workspace_agent/`, lidos em 30/12/2026 no commit `7c58aa1`.

## 1. Código atual (lido)

- `questions.py` — `Question` segura a run em `wait()`; `Questions` guarda uma pendente por agente e responde sem conferir o `id`
- `runs.py` — `_answer` e `_skip_question` respondem pela conversa em foco; `_record_question` grava a linha no fio
- `sdk_run.py` — a ferramenta `ask_question` chama `Questions.ask` e espera sem prazo
- `http.py` — `PhoneRoutes.route`, com `_RUN` casando também `/runs/{a}/pergunta`
- `guide.py` — `GuideRoutes._agent` encaminha pelo dono do agente
- `extension_runs.py` — lado do celular do espaço com extensão, só leitura

## 2. ANTES / DEPOIS

**ANTES (`questions.py`):** `answer` e `skip` só pelo agente.
**DEPOIS:** `answer_by_id` e `skip_by_id`, que só valem se o `id` ainda é o pendente, sob a mesma trava.

**ANTES (`runs.py`, `extension_runs.py`):** nada para o celular.
**DEPOIS:** `pending_question` e `answer_question`. A linha do fio leva a marca `phone`.

**ANTES (`http.py`, `guide.py`):** `GET /runs/{a}/pergunta` cai em `/runs/{a}/{r}` e responde 404.
**DEPOIS:** rota própria, conferida antes, fora do diário comum da run.

**ANTES (`chat.py`):** o cartão respondido não diz de onde veio a resposta.
**DEPOIS:** diz «Respondida pelo celular» ou «Pulada pelo celular».

## 3. Arquivos impactados

| Path                                                                             | Alteração |
| -------------------------------------------------------------------------------- | --------- |
| `questions.py`, `runs.py`, `http.py`, `guide.py`, `extension_runs.py`, `chat.py` | editar    |
| `tests/test_pergunta_celular.py`                                                 | criar     |

## 4. Testes

Todos em `tests/test_pergunta_celular.py`.

| Cenário                            | Teste                                          |
| ---------------------------------- | ---------------------------------------------- |
| Pergunta pendente                  | `test_pergunta_pendente`                       |
| Sem pergunta                       | `test_sem_pergunta`                            |
| Agente desconhecido                | `test_agente_desconhecido`                     |
| A pessoa escolhe uma opção         | `test_a_pessoa_escolhe_uma_opcao`              |
| Pular                              | `test_pular`                                   |
| Resposta atrasada                  | `test_resposta_atrasada`                       |
| Resposta incompleta                | `test_resposta_incompleta`                     |
| Editor primeiro                    | `test_editor_primeiro`                         |
| Celular primeiro                   | `test_celular_primeiro`                        |
| Espaço com extensão                | `test_espaco_com_extensao`                     |
| Log sem o texto                    | `test_log_sem_o_texto`                         |
| Pergunta pelo agente e Sem segredo | `test_guia_pergunta_pelo_agente_e_sem_segredo` |
