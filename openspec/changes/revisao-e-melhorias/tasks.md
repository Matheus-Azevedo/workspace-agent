<!-- github-issue: Matheus-Azevedo/workspace-agent#21 -->

## 1. Worktree

- [x] 1.1 A Worktree da faixa é a do Cursor, na pasta escolhida. Checkout git isolado, com a pasta principal intocada até a pessoa trazer o resultado. No chat do editor, /worktree continua a conversa nesse checkout, /apply-worktree traz as alterações para a pasta principal, /delete-worktree remove o checkout e /best-of-n dá um checkout a cada modelo. A preparação lê .cursor/worktrees.json. As duas linhas do desenho são fictícias.

## 2. Arquivos

- [x] 2.1 A aba lateral de Arquivos guarda a largura que a pessoa escolheu. Trocar de painel e voltar, recolher e abrir, e fechar e reabrir a janela não devolvem essa aba à largura inicial.

## 3. Extensões

- [x] 3.1 Cada extensão em Instaladas, Recomendadas e na busca mostra o ícone da ficha no Open VSX, o mesmo da galeria. Uma letra, uma marca geométrica ou um placeholder não cumpre.

## 4. Barra de título

- [x] 4.1 Juntar à esquerda workspace-agent, o fio e o nome da pasta, e mostrar no centro «Pesquisar arquivos por nome». A altura da barra permanece 38 px.
- [x] 4.2 Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela.

## 5. Logs

- [x] 5.1 Logs lista a ação mais recente primeiro, sem chave, sem segredo, sem URL do túnel e sem prompt.

## 6. Barra azul

- [x] 6.1 A barra tem 22 px e #007ACC, com checkout, problemas, ir para a linha, recuo, codificação, fim de linha e linguagem. O clique em problemas abre essa lista na metade da esquerda.

## 7. Chat

- [x] 7.1 Os modos Agente, Plan, Debug e Ask ficam fechados e abrem ao clique, cada um com a linha de descrição.
- [x] 7.2 O fio mostra markdown, pensamento, plano, pergunta com alternativas e linhas de ferramenta. A barra do fio é fina, sem trilho, com o polegar arredondado. O aviso «Trocou para o Composer. O limite dos outros modelos acabou.» fica na largura do compositor. O modelo marcado mostra os parâmetros.

## 8. Listagem

- [x] 8.1 A listagem de Arquivos mostra a árvore da pasta com o tema de ícone, e a barra do editor tem o recolhimento antes de Open Changes.

## 9. Conta

- [x] 9.1 Detalhes mostra o consumo do período, ou a frase de que não leu, o link azul «Abrir a conta no Cursor» com o ícone de abrir fora, a volta Contas e o bloco da chave sem revelar a chave.

## 10. Skills

- [x] 10.1 Skills lista editor, plugin, agente e a pasta da pessoa, que começa vazia. Adicionar skill cria nessa pasta. Desligar não apaga o arquivo.
