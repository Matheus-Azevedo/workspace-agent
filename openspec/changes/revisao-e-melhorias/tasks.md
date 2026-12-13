<!-- github-issue: Matheus-Azevedo/workspace-agent#21 -->

## 1. Worktree e Source Control

- [x] 1.1 A worktree é a do Cursor, na pasta escolhida. Checkout git isolado, com a pasta principal intocada até a pessoa trazer o resultado. No chat do editor, /worktree continua a conversa nesse checkout, /apply-worktree traz as alterações para a pasta principal, /delete-worktree remove o checkout e /best-of-n dá um checkout a cada modelo. A preparação lê .cursor/worktrees.json.
- [x] 1.2 A worktree identifica os repositórios git na pasta escolhida e nas subpastas (cada .git). /worktree, /apply-worktree, /delete-worktree e /best-of-n usam o repositório certo quando há um só, ou o nome indicado no comando quando há vários.
- [x] 1.3 O ícone Worktree da faixa sai. No lugar entra a Source Control nativa do Code-OSS, com o mesmo Git do workbench: repositórios, branch, mensagem e Commit, alterações e o menu dos três pontos. Ela ocupa a metade esquerda inteira.

## 2. Arquivos e Visualizador

- [x] 2.1 Arquivos mostra só a árvore e ocupa a metade esquerda inteira, sem o editor ao lado.
- [x] 2.2 Visualizador é um ícone da faixa que mostra só os arquivos abertos, na metade esquerda inteira. Abrir um arquivo em Arquivos, em Source Control, no chat ou em Problemas leva ao Visualizador. Sem arquivo aberto, o Visualizador mostra a marca vazia do editor.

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

- [x] 8.1 A listagem de Arquivos mostra a árvore da pasta com o tema de ícone. A barra do editor tem Open Changes.

## 9. Conta

- [x] 9.1 Detalhes mostra o consumo do período, ou a frase de que não leu, o link azul «Abrir a conta no Cursor» com o ícone de abrir fora, a volta Contas e o bloco da chave sem revelar a chave.
- [x] 9.2 O consumo é lido da conta, como no painel do Cursor: plano, preço e renovação; a percentagem do primeiro balde e dos outros modelos com a barra e a data em que reinicia; e, quando há limite, o uso sob demanda com o período, o gasto, o limite e o subtotal. A leitura corre fora da resposta da aba e, enquanto lê, a página mostra um indicador de carregamento.
- [x] 9.3 Configurações mostra um indicador de carregamento até chegar o primeiro documento, em vez de texto parado.
- [x] 9.4 O tema escolhido em Temas é o que a janela abre. O modo de desenvolvimento do Code-OSS não troca pelo tema da extensão.

## 10. Skills

- [x] 10.1 Skills lista editor, plugin, agente e a pasta da pessoa, que começa vazia. Adicionar skill cria nessa pasta. Desligar não apaga o arquivo.

## 11. Repositórios

- [x] 11.1 A mesma conta do Cursor liga várias contas do GitHub e várias do GitLab. Conectar confere o token no serviço e a linha mostra o usuário. Cada conexão tem o próprio Desconectar. Conectar outra conta do mesmo serviço não apaga a anterior; o mesmo usuário conectado de novo troca só o token dele. O token não aparece na tela, no log nem no celular, e repositorios.json fica em 0600. Sair tira as conexões da conta da lista e da run; Apagar remove do disco.
- [x] 11.2 Cada conexão lista os repositórios daquele usuário com o próprio token.

## 12. MCP e plugins

- [x] 12.1 Pesquisar servidores MCP e plugins pelo nome, e pesquisar o marketplace ao adicionar plugin.
- [x] 12.2 Remover servidor e plugin, diferente de Desligar. Remover o servidor apaga o registro e o segredo dele. Remover o plugin apaga a cópia baixada e os servidores que ele trouxe; a pasta desta máquina continua no disco.
- [x] 12.3 Adicionar servidor deste computador (comando e variáveis) ou de endereço (URL e cabeçalho). A linha mostra o estado e o número de ferramentas lidos do servidor. Entrar faz o login do servidor que pede, no perfil do navegador da conta em uso. Ligar e Desligar.
- [x] 12.4 Adicionar plugin do marketplace do Cursor, de um repositório git ou de uma pasta desta máquina. O plugin traz os servidores MCP e as skills dele.
- [x] 12.5 A run chama só os servidores ligados da conta em uso. O comando, o endereço e o segredo não aparecem na tela, no log nem no celular.

## 13. Skills na run

- [x] 13.1 A run do chat recebe as skills ligadas do editor, dos plugins, do agente e da pasta da pessoa, lidas de skills.json a cada envio. A skill desligada fica fora da run e o arquivo continua. A lista não é colada no prompt.

## 14. Chat

- [x] 14.1 O markdown mostra títulos, lista numerada, lista aninhada, itálico, tachado, link, citação em bloco, linha horizontal e lista de tarefas, além do que já mostrava.
- [x] 14.2 A imagem que a run gera aparece no fio.
- [x] 14.3 A pergunta com alternativas segura a run. A escolha, o campo Outro, Pular e Continuar entregam a resposta à run, e depois a pergunta mostra a resposta.
- [x] 14.4 O plano e as tarefas mostram o estado de cada tarefa e a contagem pelo estado. Construir passa a conversa para Agente e executa o plano.
- [x] 14.5 O pensamento abre e fecha, e continua aberto quando o fio atualiza.
- [x] 14.6 Cada linha de ferramenta tem o verbo da ferramenta, o diff +/− quando houver e a falha em vermelho.
- [x] 14.7 Com a run em curso, o fio atualiza sozinho: Trabalhando, o passo atual e o texto chegando. Parar cancela.
- [x] 14.8 Copiar copia o bloco de código. A citação arquivo:linha abre o arquivo da pasta escolhida naquela linha.
