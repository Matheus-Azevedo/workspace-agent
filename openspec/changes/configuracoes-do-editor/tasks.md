<!-- github-issue: Matheus-Azevedo/workspace-agent#16 -->

## 1. Pastas e arquivos

- [x] 1.1 Cadastrar pastas só em Configurações, com Retirar e Escolher pasta
- [x] 1.2 Ao escolher uma pasta, mostrar só os arquivos e as worktrees dela, e o nome na barra de título

## 2. Abas

- [x] 2.1 Montar o menu horizontal Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App e Área de trabalho
- [x] 2.2 Guardar mais de uma conta do Cursor, cada uma com o seu cliente. O clique troca a conta em uso sem sair da outra. Detalhes abre a página dessa conta, com o período da conta, não o gasto de um agente, e a chave oculta. Sem esse período, o chat não troca para o Composer. O link Abrir a conta no Cursor abre cursor.com/dashboard, em texto, com o ícone de abrir fora, sem botão cheio. Se a leitura falhar, a página diz isso e o link fica. A volta é o texto Contas com a seta, sem botão cheio
- [x] 2.3 Oferecer Dark+, Cursor Dark e Cursor Light, File Icon Theme e Product Icon Theme como no desenho. A escolha do ícone de arquivo pinta a lista, a aba e a busca. None tira o ícone
- [x] 2.4 Na aba App, mostrar Cabo e Wi-Fi e o túnel desligado, com o mesmo segredo e sem a chave
- [x] 2.5 Na aba Área de trabalho, gravar o lançador desta cópia com Criar atalho, sem virar instalador
- [x] 2.6 Na aba Repositórios, conectar GitHub e GitLab da conta em uso, sem mostrar a chave. O token guarda a conta. Conectar abre o perfil `browser/<id>/` dessa conta. Relogar renova o token nesse perfil. Sair deixa os tokens no disco. Apagar remove os dessa conta
- [x] 2.7 Na aba MCP e plugins, listar os servidores da conta em uso, como no Cursor, sem comando, endereço nem segredo. Cada servidor em `mcp.json` guarda a conta que entrou e o segredo dela. Entrar abre o perfil `browser/<id>/` dessa conta. A run chama só os ligados dessa conta e abre site nesse perfil. Relogar renova a sessão no mesmo perfil. Sair deixa servidores, tokens, conversas e o perfil no disco. Apagar remove os dessa conta e deixa os da outra
- [x] 2.8 Na aba Skills, listar as skills instaladas por grupo, com Ligar e Desligar, sem apagar o arquivo, e Adicionar skill na pasta da pessoa
- [x] 2.9 Gravar cada aba no diretório desta cópia. Conta em `accounts.json`, Pastas em `folders.json`, o modelo em `model.json`, App em `phone-secret.json`, Repositórios em `repositorios.json` com a conta em cada token, MCP e plugins em `mcp.json` com a conta em cada servidor, o login de navegador em `browser/<id>/`, Skills em `skills.json` só com o interruptor. Chave, segredo e token em modo `0600`, fora da tela e do log. Tema, zoom e layout ficam em `editor/`
