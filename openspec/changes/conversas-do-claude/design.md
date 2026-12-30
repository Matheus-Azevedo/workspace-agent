# Desenho

Aprovado pela pessoa em `esboco-conversas.png`, com a lista nativa do editor (`QuickPick`).

## O que foi medido (extensão 2.1.358, janela de teste separada)

- `claude-vscode.editor.open` recebe o id da conversa e abre a certa. Com ela já aberta, vai para a aba dela.
- A extensão só lista e abre conversa nascida no celular (`entrypoint` `sdk-cli`) quando `claudeCode.claudeProcessWrapper` está preenchida, isto é, na janela com a ponte. Sem a ponte, o comando abre uma aba vazia.

## Decisões

1. A lista vem do computador (`GET /editor/conversas`), pela mesma leitura do celular. Não depende da lista da extensão.
2. Sem a ponte, a conversa do celular aparece na lista, e escolhê-la diz para ligar «Claude pelo celular» e reabrir o espaço.
3. Em uso no celular, a janela pergunta antes de abrir: ela não mostraria o resto ao vivo.
4. O comando é interno da extensão e pode mudar numa atualização. Se falhar, a janela avisa, e o histórico da extensão continua a funcionar.
