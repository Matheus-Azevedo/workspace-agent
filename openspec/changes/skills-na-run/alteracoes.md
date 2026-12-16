# Alterações durante a construção

A change foi proposta antes da `espacos`, com duas partes: skills ligadas na run e pergunta no celular.

## 2026-12-16 — Revisão para os espaços, antes do código

- A parte das skills sai: a `revisao-e-melhorias` já a entregou (task 13.1, requisito «Skills ligadas na run do chat», teste `tests/test_melhorias.py::test_13_1_run_skills_respect_disabled_and_personal`). A task 1.1 fica marcada como feita e o delta `skills` foi retirado.
- A change fica só com a pergunta no celular e passa a depender da `espacos` (#24): o celular fala com o guia, que encaminha ao runtime dono do agente.
- O formato saiu do aberto «a escuta define» da `pergunta-na-conversa` do app: `GET`/`POST /runs/{agentId}/pergunta`, com o `id` da pergunta (D1, D2). As nove rotas de hoje não mudam.
- A pergunta é uma só para editor e celular; vale a primeira resposta (D3). Vale para Cursor e, depois da `claude-na-run`, Claude (D4).
- Novo delta `guia`: «Encaminhar ao espaço» ganha as duas rotas.
- A issue #12 estava fechada com a change ativa; foi reaberta.
