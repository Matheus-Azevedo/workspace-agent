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
- [x] 12.6 Servidor stdio com `npx`/`node` ou placeholders do plugin (`${PLUGIN_DATA}`, etc.) resolve para o Node do nvm ou da cópia do instalar, grava caminho absoluto, põe o bin no PATH do env e não depende do PATH da sessão gráfica. Comando e env não aparecem na tela nem no log.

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
- [x] 14.9 O texto que chega não perde token repetido. A escuta acorda com o aviso da porta, sem relógio, e manda só os blocos do fio que mudaram; o webview troca só esses blocos, uma vez por frame.

## 15. Instalar e página antiga

- [x] 15.1 A aba Área de trabalho explica o que o botão faz e mostra Instalar. O clique abre um modal que pergunta e lista os passos, com os que pedem a senha de administrador. Não fecha sem enviar nada ao runtime.
- [x] 15.2 Sim corre scripts/instalar --app em segundo plano. O modal acompanha pelo pending da aba: cada passo a fazer, a correr, feito, já estava feito ou falhou, a saída resumida e o resultado. A falha diz o passo e o que fazer. Sem chave, segredo, token nem endereço do túnel no modal e em instalar.log.
- [x] 15.3 scripts/instalar verifica e só faz o que falta: Python 3.11+, pacotes do sistema com pkexec, .venv, pip install -e ., ../code-oss no ramo workspace-agent, Node da .nvmrc fora do PATH da sessão, pnpm via corepack, pnpm install, compile, electron e os atalhos. Com --app, dependências, compilação e Electron só são verificados. Repetir não estraga nada.
- [x] 15.4 O runtime lança ../code-oss/.build/electron/code-oss direto, com as variáveis do code.sh e --no-sandbox; code-oss no PATH fica como alternativa. Sem janela, o runtime sai com erro. scripts/abrir-janela grava o log em ~/.local/share/workspace-agent/ e notifica quando a janela não abre.
- [x] 15.5 O atalho fica na área de trabalho e em ~/.local/share/applications/, os dois confiáveis.
- [x] 15.6 A aba App mostra o endereço de fora, Copiar endereço e Desligar túnel com o túnel ligado, e avisa quando o caminho de fora cai.
- [x] 15.7 A aba App mostra Instalar cloudflared quando a verificação não acha o binário; com confirmação, baixa em segundo plano para ~/.local/bin.
- [x] 15.8 A página antiga sai da escuta local: rotas, render__, /pulso e /base.css. Ficam /editor/_, /mcp/retorno e /aplicativo/fechar. A HomeListener não muda.
- [x] 15.9 Os testes da página antiga saem ou passam a usar editor_settings e /editor/configuracoes.
- [x] 15.10 README, docs/02-requisitos.md, docs/03-arquitetura-e-stack.md, CONVENCOES e ADR deixam de citar a página antiga e o botão de atalho, e o README manda correr scripts/instalar.
- [x] 15.11 Com o ambiente da sessão gráfica (env -i e systemctl --user show-environment) e sem node no PATH, o Exec do atalho abre a janela.

## 16. Início na janela inteira

- [x] 16.1 O Início usa a largura toda da janela: espaços e contas em cartões, com o número de colunas pela largura, e a página cresce na mesma proporção em tela larga. Formulários ficam numa coluna de até 760 px no centro.
- [x] 16.2 A janela do Início abre maximizada, com a barra de título. Só o modo gravado muda; tamanho, posição e zoom ficam. A janela de um espaço continua com o tamanho dela.
- [x] 16.3 A página Celular segue as outras: título, um cartão por assunto na largura da janela, o estado no alto de cada cartão e Copiar ao lado de cada campo.
- [x] 16.4 As quatro páginas têm o título, a largura e o menu no mesmo lugar. Só o conteúdo rola, e trocar de página começa do alto.

## 17. Reiniciar a janela

- [x] 17.1 A ordem da faixa e os itens ocultos continuam depois de reiniciar, também quando as extensões demoram a registrar ou uma delas sai e volta.
- [x] 17.2 O tema escolhido continua depois de reiniciar, também com comentário ou vírgula sobrando em `settings.json`. Arquivo que não dá para ler não é regravado.
- [x] 17.3 Abrir Configurações não troca o tema nem os ícones já escolhidos. Um tema fora da aba aparece pelo nome, e a barra de título dele leva a cor do espaço.

## 18. API no Início

- [x] 18.1 O guia guarda na memória os últimos 200 pedidos do celular: hora, método, rota sem ids, espaço, por onde veio, retorno, tempo e o motivo da falha. Pedido, resposta, segredo, id e endereço do túnel ficam fora. Consultas iguais viram uma linha com contador.
- [x] 18.2 A página API mostra o estado da casa e do túnel, o último pedido, os totais desde que o guia subiu, os pedidos recentes e as onze rotas. Atualiza sozinha enquanto está à vista, sem desfazer um formulário aberto noutra página.
- [x] 18.3 Testar existe nas quatro consultas e não sobe o runtime de um espaço fechado. Limpar lista mantém os totais.
- [x] 18.4 Com o guia fora do ar ou anterior a esta página, a API diz o que fazer.
- [x] 18.5 A página API cabe na janela: Pedidos recentes e Rotas rolam dentro do cartão, e a atualização não tira a lista do lugar. Em janela estreita, a página rola.

## 19. Escuta da casa exposta à rede

- [x] 19.1 O segredo é conferido antes de ler o corpo. O corpo aceito vai até 1 MB; acima, 413. Tamanho inválido ou corpo cortado, 400.
- [x] 19.2 O pedido inteiro chega em 15 s ou a conexão cai. No máximo 64 conexões, 48 por endereço.
- [x] 19.3 Depois de 30 recusas de segredo por minuto da mesma origem, 429 com `Retry-After`. O segredo certo passa sempre.
- [x] 19.4 Segredo com acento dá 401, e defeito numa rota dá 500 sem o texto do erro. O cabeçalho `Server` não diz a versão do Python.
- [x] 19.5 O registro de Logs guarda as 5000 linhas mais novas, e o da escuta, 500.

## 20. Contrato do celular na versão 1

- [x] 20.1 Rotas em `/v1` com o erro em JSON e um código por motivo. As rotas sem prefixo continuam para o app anterior.
- [x] 20.2 Rota desconhecida dá 404, método errado dá 405 com `Allow`, e corpo que não é um objeto JSON dá 400.
- [x] 20.3 O mesmo `sendId` com o mesmo texto não abre outra run, também com o primeiro envio ainda em curso.
- [x] 20.4 A porta da casa atende HTTPS com certificado próprio e prova ao app que conhece o segredo. Depois do primeiro pedido cifrado, o Wi-Fi sem cifra recebe 426.
- [x] 20.5 Conferir no celular, pelo Wi-Fi, com o app da change `contrato-cifrado` do `cloud-agent`.
