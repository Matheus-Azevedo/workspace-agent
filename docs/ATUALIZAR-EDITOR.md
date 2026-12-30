# Atualizar o editor

**Data:** 2026-12-30

O editor é o Code-OSS com poucas mudanças, no ramo `workspace-agent` do fork. Uma vez por mês, ou quando o VS Code publicar uma correção de segurança, ele recebe a versão estável mais nova. Nunca o `main`: ele muda todo dia e conflita mais.

## Ver antes, sem mudar nada

Em `../code-oss`, com `NOVA` sendo a versão estável e `BASE` a versão de onde o ramo saiu (`689f4929` até a primeira atualização; depois, a última aplicada):

```sh
git ls-remote --tags origin | grep -oE '[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1
git fetch --depth=1 --no-tags origin tag NOVA
git merge-tree --write-tree --name-only --merge-base=BASE HEAD NOVA
```

A saída lista os conflitos. Em 30/12/2026, a 1.151.1 não tinha nenhum.

## Aplicar

1. Feche todas as janelas do workspace-agent: a compilação troca os arquivos que elas usam.
2. Crie um ramo de trabalho a partir de `workspace-agent` e junte a versão nova nele.
3. `pnpm install --frozen-lockfile`, depois `pnpm run typecheck-client`. Tem de terminar sem erro.
4. `pnpm run compile` e `pnpm run electron`.
5. No `workspace-agent`, rode os testes: vários leem o editor compilado.
6. Abra o Início, um espaço Cursor e um espaço Claude. Confira a faixa, o chat, o terminal e o tema depois de reabrir.
7. Só então junte ao ramo `workspace-agent` e anote aqui a versão aplicada.

Se algo falhar, volte ao ramo `workspace-agent` e compile de novo.

## Histórico

| Data       | Base                                  |
| ---------- | ------------------------------------- |
| 2026-12-10 | `689f4929` (1.151.0, desenvolvimento) |
