<!-- github-issue: Matheus-Azevedo/workspace-agent#14 -->

## 1. Contrato

- [ ] 1.1 Tratar `docs/design/editor.html` como a tela a reproduzir, sem reinterpretar ordem, cópia ou cor
- [ ] 1.2 Manter o processo Python como runtime e o celular como cliente da mesma API
- [ ] 1.3 Não implementar o chat em `GET /` da change `conversa-na-janela`

## 2. Casca

- [ ] 2.1 Abrir a extensão sobre o Code-OSS, sem fork e sem o marketplace da Microsoft. A galeria de extensões é o Open VSX
- [ ] 2.2 Fixar o chat numa metade e trocar a outra entre Arquivos, Worktree, Terminal, Logs, Extensões e Configurações
- [ ] 2.3 Desenhar a barra de 48 pixels só com ícones, Configurações no fim, marca branca no escolhido
- [ ] 2.4 Pintar a abertura no Dark+ e a barra de status em `#007ACC`
- [ ] 2.5 Aplicar Ctrl e +, Ctrl e - e Ctrl e 0 no tamanho da janela
- [ ] 2.6 Fazer a barra de status abrir checkout, Problemas, ir para a linha, recuo, codificação, fim de linha e linguagem, como no Cursor e no VS Code
- [ ] 2.7 Pôr a busca do Cursor no centro da barra de título. Ctrl e P pesquisa arquivos. Ctrl, Shift e P abre os comandos. Abrir a busca não muda a altura da barra nem empurra a janela. O nome e a pasta ficam juntos à esquerda. Minimizar, maximizar e fechar ficam à direita

## 3. Pastas, arquivos e worktree

- [ ] 3.1 Cadastrar pastas só em Configurações, com Retirar e Escolher pasta
- [ ] 3.2 Ao escolher uma pasta, mostrar só os arquivos e as worktrees dela, e o nome na barra de título

## 4. Configurações

- [ ] 4.1 Montar o menu horizontal Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App e Área de trabalho
- [ ] 4.2 Guardar mais de uma conta do Cursor. O clique troca a conta em uso sem sair da outra. Detalhes abre a página dessa conta, com plano, uso e chave oculta. A volta é o texto Contas com a seta, sem botão cheio
- [ ] 4.3 Oferecer Dark+, Cursor Dark e Cursor Light, File Icon Theme e Product Icon Theme como no desenho. A escolha do ícone de arquivo pinta a lista, a aba e a busca. None tira o ícone
- [ ] 4.4 Na aba App, mostrar Cabo e Wi-Fi e o túnel desligado, com o mesmo segredo e sem a chave
- [ ] 4.5 Na aba Área de trabalho, gravar o lançador desta cópia com Criar atalho, sem virar instalador
- [ ] 4.6 Na aba Repositórios, conectar GitHub e GitLab sem mostrar a chave
- [ ] 4.7 Na aba MCP e plugins, listar servidores e plugins como no Cursor, sem comando, endereço nem segredo
- [ ] 4.8 Na aba Skills, listar as skills instaladas por grupo, com Ligar e Desligar, sem apagar o arquivo, e Adicionar skill na pasta da pessoa

## 5. Extensões

- [ ] 5.1 Abrir a busca no Open VSX, com Instaladas e Recomendadas, no lugar da outra metade. Não listar sozinha a pasta do Cursor nem a do VS Code. Instalar aqui o `.vsix` que já está nessas pastas. Extensão de API só do Cursor ou só da Microsoft não roda

## 6. Chat

- [ ] 6.1 Usar abas, uma conversa visível, mais e fechar. No fim da faixa, o mais fica na frente do ícone de histórico
- [ ] 6.2 Abrir os modos Agente, Plan, Debug e Ask, e o seletor de modelo com busca, Auto e parâmetros
- [ ] 6.3 Guardar o histórico e reabrir uma aba fechada com o fio
- [ ] 6.4 Persistir conversas, pasta escolhida, arquivo aberto e configurações ao fechar a janela
- [ ] 6.5 Fazer o celular listar, continuar e parar as conversas deste editor. O chat já aberto no Cursor não entra
- [ ] 6.6 Mostrar no chat os tipos do Cursor: markdown, pensamento, plano, pergunta com alternativas e as linhas de ferramenta, com o fio rolando na metade
- [ ] 6.7 Prender cada conversa à pasta e à conta em que nasceu. Trocar pasta ou conta troca as abas e o histórico, sem mover nem apagar o fio. O chat novo nasce na pasta escolhida e na conta em uso

## 7. Fora desta change

- [ ] 7.1 Não puxar skills na run nem retomada após o processo cair. Continuam nas changes já abertas. A pergunta com alternativas do chat da IDE está nesta change. A do celular continua em `skills-na-run`
