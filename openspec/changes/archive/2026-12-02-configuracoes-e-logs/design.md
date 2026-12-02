## Context

A janela em `127.0.0.1` hoje tem quatro páginas: Pastas, Chave, Celular e Túnel. A lista de pastas cresce e empurra o resto quando está numa aba própria. A escuta da casa já guarda `método caminho status` e não pode receber a URL pública. A chave e o segredo continuam fora do log.

## Goals / Non-Goals

**Goals:**

- Duas abas: Configurações e Logs.
- Configurações empilha Chave, Celular, Túnel, Área de trabalho e, por último, Pastas, com o mesmo bloco visual.
- Cada ação concluída e cada falha viram uma linha, com o retorno. A resposta da run também entra. A mais recente aparece primeiro. Erro usa uma marca visual própria.
- A linha não contém a chave, o segredo, a URL do túnel nem o texto do prompt.

**Non-Goals:**

- Mostrar uma tela de conversa nesta janela.
- Alterar o log técnico `método caminho status` da escuta da casa.
- Instalar biblioteca.

## Decisions

1. A raiz `GET /` e os caminhos `/chave`, `/celular` e `/tunel` desenham a mesma página Configurações. Os formulários continuam nos caminhos de hoje, para o diálogo e o envio não mudarem de contrato.
2. A ordem é Chave, Celular, Túnel, Área de trabalho, Pastas. A lista fica no último bloco porque ela cresce. O botão Criar atalho grava `workspace-agent.desktop` na área de trabalho, com `Exec` em `scripts/abrir-janela` desta cópia e o ícone próprio `docs/design/icone.jpg`. Abaixo da conta confirmada, a Chave lista os modelos e os pontos devolvidos por ela, com Auto e o botão Atualizar.
3. O registro mora num `Journal` do caso de uso, fora do domínio. A página só recebe o texto já seguro.
4. A queda do túnel grava a linha no callback da ligação, porque ninguém está no meio de um POST. As outras linhas saem da ação que acabou de ocorrer.
5. Falha da escuta da casa entra no mesmo journal com a frase já fixa da resposta e o código de retorno. Acompanhar uma run grava a resposta, o retorno da ferramenta e o estado, só das linhas novas. Um pedido recusado entra como erro, sem o valor apresentado.
6. Cada seção de Configurações é um quadrado próprio: fundo branco, borda e cantos arredondados, na classe `.panel`. O erro do log usa `.logline.err`. Sem biblioteca.

## Risks / Trade-offs

- [A raiz passa a mostrar o segredo e o campo da chave] → o caderno e as specs de processo, pastas e túnel registram essa quebra. O valor continua fora do log.
- [Muitos erros de run enchem a lista] → o retorno entra uma vez; a leitura seguinte da mesma run não repete a resposta já gravada.
- [Dois diálogos ao mesmo tempo] → a página mostra um, na ordem Chave, Celular, Túnel, Pastas.
