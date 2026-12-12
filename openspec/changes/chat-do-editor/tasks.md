<!-- github-issue: Matheus-Azevedo/workspace-agent#17 -->

## 1. Chat

- [x] 1.1 Usar abas, uma conversa visível, mais e fechar. No fim da faixa, o mais fica na frente do ícone de histórico
- [x] 1.2 Abrir os modos Agente, Plan, Debug e Ask, e o seletor de modelo com busca, Auto e parâmetros. Com a run em curso, enviar chama steer e o fio mostra os eventos na hora: Trabalhando, o passo atual e o texto que chega. Se a conta recusar, a tela diz que a mensagem não entrou. Parar cancela. Com os outros modelos esgotados, trocar para o Composer e avisar na mesma largura do compositor. A barra da direita do fio é a do Cursor: fina, sem trilho, polegar arredondado
- [x] 1.3 Guardar o histórico e reabrir uma aba fechada com o fio
- [x] 1.4 Persistir cada conversa em `conversations.json`, na raiz do diretório desta cópia: id do agente, pasta, conta e o fio, inclusive aba fechada, sem chave, segredo ou token. O arquivo aberto volta pelo workbench em `editor/`. Cada conta tem o seu cliente do SDK
- [x] 1.5 Fazer o celular listar, continuar e parar as conversas deste editor. O chat já aberto no Cursor não entra. Quando o processo sobe de novo, a continuação chama resume com o agente já salvo
- [x] 1.6 Mostrar no chat os tipos do Cursor a partir dos eventos da run, enquanto ela corre: markdown, pensamento, plano, pergunta com alternativas e as linhas de ferramenta, com o fio rolando na metade
- [x] 1.7 Prender cada conversa à pasta e à conta em que nasceu. Trocar pasta ou conta troca as abas e o histórico, sem mover nem apagar o fio. O chat novo nasce na pasta escolhida e na conta em uso. Sair tira a conta da lista e deixa os fios, os servidores MCP e o perfil no disco, no mesmo id. Relogar não apaga. Apagar remove os dessa conta e deixa os da outra

## 2. Fora desta change

- [x] 2.1 Não puxar as skills ligadas para dentro desta change. A run que as usa fica em `skills-na-run`. A pergunta com alternativas do chat da IDE está nesta change. A escuta que entrega essa pergunta ao celular fica em `skills-na-run`. A tela fica no app
