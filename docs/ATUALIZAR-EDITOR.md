# Atualizar o editor

**Data:** 2026-12-30

O editor é o VS Code oficial com as mudanças de `editor/` ([ADR-010](adr/ADR-010-editor-por-mudancas.md)). Uma vez por mês, ou quando o VS Code publicar uma correção de segurança, ele passa para a versão estável mais nova. Nunca para o `main`, que muda todo dia e conflita mais.

## Mudar algo no editor

Edite os arquivos em `../code-oss`, compile e teste. Depois guarde o resultado aqui:

```sh
scripts/editor gerar ../code-oss
```

## Passar para uma versão nova

Trabalhe numa pasta separada; o editor em uso não é tocado.

1. Veja a versão estável mais nova e o commit dela. Se houver uma linha terminada em `^{}`, o commit é o dela.

   ```sh
   git ls-remote --tags https://github.com/microsoft/vscode.git | grep -E '/[0-9]+\.[0-9]+\.[0-9]+(\^\{\})?$' | sort -t/ -k3 -V | tail -2
   ```

2. Escreva os dois em `editor/VERSAO` e monte: `scripts/editor montar /caminho/editor-novo`.
3. Se um _patch_ não aplicar, o comando diz qual. Na pasta `.parcial`, aplique-o com `git apply --3way`, resolva o conflito e rode `scripts/editor gerar` nela.
4. Compile com `WORKSPACE_AGENT_CODE_OSS=/caminho/editor-novo scripts/instalar --passos dependencias,compilar,electron`. Rode também `pnpm run typecheck-client` na pasta: tem de terminar sem erro.
5. Com a mesma variável, rode os testes e abra o Início, um espaço Cursor e um espaço Claude.
6. Feche todas as janelas e rode `scripts/instalar`: ele refaz `../code-oss` e compila.

Se algo falhar, volte `editor/` ao commit anterior e rode `scripts/instalar` de novo.
