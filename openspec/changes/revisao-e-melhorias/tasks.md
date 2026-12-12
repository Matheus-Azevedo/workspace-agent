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

## 11. Repositórios

- [ ] 11.1 A mesma conta do Cursor liga várias contas do GitHub e várias do GitLab. Conectar confere o token no serviço e a linha mostra o usuário. Cada conexão tem o próprio Desconectar. Conectar outra conta do mesmo serviço não apaga a anterior; o mesmo usuário conectado de novo troca só o token dele. O token não aparece na tela, no log nem no celular, e repositorios.json fica em 0600. Sair tira as conexões da conta da lista e da run; Apagar remove do disco.
- [ ] 11.2 Cada conexão lista os repositórios daquele usuário com o próprio token.

## 12. MCP e plugins

- [ ] 12.1 Pesquisar servidores MCP e plugins pelo nome, e pesquisar o marketplace ao adicionar plugin.
- [ ] 12.2 Remover servidor e plugin, diferente de Desligar. Remover o servidor apaga o registro e o segredo dele. Remover o plugin apaga a cópia baixada e os servidores que ele trouxe; a pasta desta máquina continua no disco.
- [ ] 12.3 Adicionar servidor deste computador (comando e variáveis) ou de endereço (URL e cabeçalho). A linha mostra o estado e o número de ferramentas lidos do servidor. Entrar faz o login do servidor que pede, no perfil do navegador da conta em uso. Ligar e Desligar.
- [ ] 12.4 Adicionar plugin do marketplace do Cursor, de um repositório git ou de uma pasta desta máquina. O plugin traz os servidores MCP e as skills dele.
- [ ] 12.5 A run chama só os servidores ligados da conta em uso. O comando, o endereço e o segredo não aparecem na tela, no log nem no celular.

## 13. Skills na run

- [ ] 13.1 A run do chat recebe as skills ligadas do editor, dos plugins, do agente e da pasta da pessoa, lidas de skills.json a cada envio. A skill desligada fica fora da run e o arquivo continua. A lista não é colada no prompt.

## 14. Chat

- [ ] 14.1 O markdown mostra títulos, lista numerada, lista aninhada, itálico, tachado, link, citação em bloco, linha horizontal e lista de tarefas, além do que já mostrava.
- [ ] 14.2 A imagem que a run gera aparece no fio.
- [ ] 14.3 A pergunta com alternativas segura a run. A escolha, o campo Outro, Pular e Continuar entregam a resposta à run, e depois a pergunta mostra a resposta.
- [ ] 14.4 O plano e as tarefas mostram o estado de cada tarefa e a contagem pelo estado. Construir passa a conversa para Agente e executa o plano.
- [ ] 14.5 O pensamento abre e fecha, e continua aberto quando o fio atualiza.
- [ ] 14.6 Cada linha de ferramenta tem o verbo da ferramenta, o diff +/− quando houver e a falha em vermelho.
- [ ] 14.7 Com a run em curso, o fio atualiza sozinho: Trabalhando, o passo atual e o texto chegando. Parar cancela.
- [ ] 14.8 Copiar copia o bloco de código. A citação arquivo:linha abre o arquivo da pasta escolhida naquela linha.
