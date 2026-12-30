# Alterações durante a construção

A change foi proposta antes da `espacos`, com duas partes: skills ligadas na run e pergunta no celular.

## 2026-12-16 — Revisão para os espaços, antes do código

- A parte das skills sai: a `revisao-e-melhorias` já a entregou (task 13.1, requisito «Skills ligadas na run do chat», teste `tests/test_melhorias.py::test_13_1_run_skills_respect_disabled_and_personal`). A task 1.1 fica marcada como feita e o delta `skills` foi retirado.
- A change fica só com a pergunta no celular e passa a depender da `espacos` (#24): o celular fala com o guia, que encaminha ao runtime dono do agente.
- O formato saiu do aberto «a escuta define» da `pergunta-na-conversa` do app: `GET`/`POST /runs/{agentId}/pergunta`, com o `id` da pergunta (D1, D2). As nove rotas de hoje não mudam.
- A pergunta é uma só para editor e celular; vale a primeira resposta (D3). Vale para Cursor e, depois da `claude-na-run`, Claude (D4).
- Novo delta `guia`: «Encaminhar ao espaço» ganha as duas rotas.
- A issue #12 estava fechada com a change ativa; foi reaberta.

## 2026-12-30 — Construção

- A `espacos` foi arquivada e o provedor `claude` foi descontinuado (ADR-008). Saem o requisito «Pergunta de qualquer provedor» e a espera pela `claude-na-run`. Entra o requisito «Espaço com extensão».
- A origem da resposta fica na marca `phone` da linha, não no estado, porque o chat só desenha como respondida a linha `answered` ou `skipped`.
- O log ganhou requisito próprio, e a leitura da pergunta não entra em Logs: o app a repete a cada 2 segundos.
- `answers` com mais respostas do que perguntas, ou com resposta em branco, também recebe 400.
