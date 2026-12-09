## Why

O workspace deixa de ser só a janela pequena de configuração e passa a ser um editor. A pessoa decidiu construir essa IDE em cima do Code-OSS e do SDK do Cursor, reaproveitando o processo que já existe. O motivo da IDE é o celular: o Cursor não entrega a lista do chat já aberto nele, e as conversas nascidas neste processo são as que o app lista, continua e para, inclusive depois de a janela fechar. O desenho anotado em `docs/design/editor.html` é o contrato visual. A implementação segue esse arquivo à risca.

## What Changes

- A superfície do produto passa a ser o editor. O chat ocupa uma metade e fica. A outra metade mostra uma coisa só por vez.
- O menu lateral é só de ícones, na ordem do desenho, com Configurações no fim.
- As cores de abertura são as do Dark+ deste Cursor. Temas, ícones de arquivo e ícones de produto ficam em Configurações. O tema de ícone de arquivo pinta a lista de arquivos.
- A busca de extensões consulta o Open VSX. As extensões já instaladas no Cursor e no VS Code não aparecem sozinhas. O `.vsix` que já está na máquina instala uma cópia aqui. O marketplace da Microsoft fica de fora. Plugin de MCP continua na aba MCP e plugins.
- O cadastro de pastas fica em Configurações. A pasta escolhida é a que Arquivos e Worktree mostram.
- Configurações tem a aba App, com o cabo, o Wi-Fi e o túnel que o celular já usa.
- Configurações tem a aba Repositórios, para conectar GitHub e GitLab.
- Configurações tem a aba MCP e plugins, no arranjo do Cursor. O comando, o endereço e o segredo não aparecem.
- Configurações tem a aba Skills. Ela lista as skills do editor, as de cada plugin, as do agente e as da pasta da pessoa. Desligar não apaga o arquivo.
- A aba Conta guarda mais de uma conta do Cursor. O clique troca a conta em uso sem sair da outra. Detalhes abre a página dessa conta. A volta é o texto Contas com a seta, sem botão cheio. Essa troca substitui o contorno de um atalho de área de trabalho por conta.
- As conversas criadas neste editor são as que o celular alcança em Diretório local. O chat já aberto no Cursor fica de fora.
- Cada conversa fica na pasta e na conta em que nasceu. Trocar pasta ou conta troca as abas e o histórico. O chat novo nasce na pasta escolhida e na conta em uso.
- Configurações tem a aba Área de trabalho, com o lançador desta cópia. O instalador fica para depois.
- O chat segue o do Cursor: abas, histórico que sobrevive ao fechar a janela, modos, modelos e os tipos de mensagem. Markdown, pensamento, plano, pergunta com alternativas e as linhas de ferramenta.
- Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela.
- A barra azul faz o que a do Cursor e a do VS Code fazem: checkout, problemas, ir para a linha, recuo, codificação, fim de linha e linguagem.
- A busca do Cursor fica no centro da barra de título. O nome do programa e a pasta ficam juntos à esquerda. Minimizar, maximizar e fechar ficam à direita. Ctrl e P pesquisa arquivos. Ctrl, Shift e P abre os comandos.
- Fechar a janela guarda conversas, pasta escolhida, arquivo aberto e configurações.
- A change `conversa-na-janela` descreveu esse agente na janela pequena. Essa janela não é a superfície. A issue dela permanece aberta e não se implementa aquele `GET /`.

## Capabilities

### New Capabilities

- `ide`: o editor, o contrato visual de `docs/design/editor.html` e o que a janela guarda ao fechar.

### Modified Capabilities

## Impact

- Entra uma extensão sobre o Code-OSS. O processo Python continua o runtime: chave, pastas, runs, comandos, modelo e a API do celular. O celular continua cliente desse processo.
- Não se faz fork do Code-OSS nesta change. Não se copia asset do Cursor. Não se implementa código até que seja pedido.
- `docs/design/editor.html` manda sobre qualquer texto desta change quando os dois divergirem.
