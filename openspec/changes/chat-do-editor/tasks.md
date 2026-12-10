<!-- github-issue: Matheus-Azevedo/workspace-agent#17 -->

## 1. Chat

- [ ] 1.1 Usar abas, uma conversa visível, mais e fechar. No fim da faixa, o mais fica na frente do ícone de histórico
- [ ] 1.2 Abrir os modos Agente, Plan, Debug e Ask, e o seletor de modelo com busca, Auto e parâmetros. Com a run em curso, enviar direciona essa run e o fio mostra Trabalhando, o passo atual e o texto que chega. Parar cancela. Com os outros modelos esgotados, trocar para o Composer e avisar na mesma largura do compositor. A barra da direita do fio é a do Cursor: fina, sem trilho, polegar arredondado
- [ ] 1.3 Guardar o histórico e reabrir uma aba fechada com o fio
- [ ] 1.4 Persistir conversas, pasta escolhida, arquivo aberto e configurações ao fechar a janela
- [ ] 1.5 Fazer o celular listar, continuar e parar as conversas deste editor. O chat já aberto no Cursor não entra. Quando o processo sobe de novo, a continuação usa o mesmo agente já salvo
- [ ] 1.6 Mostrar no chat os tipos do Cursor: markdown, pensamento, plano, pergunta com alternativas e as linhas de ferramenta, com o fio rolando na metade
- [ ] 1.7 Prender cada conversa à pasta e à conta em que nasceu. Trocar pasta ou conta troca as abas e o histórico, sem mover nem apagar o fio. O chat novo nasce na pasta escolhida e na conta em uso

## 2. Fora desta change

- [ ] 2.1 Não puxar as skills ligadas para dentro desta change. A run que as usa fica em `skills-na-run`. A pergunta com alternativas do chat da IDE está nesta change. A escuta que entrega essa pergunta ao celular fica em `skills-na-run`. A tela fica no app
