# Janela do workspace-agent

A janela que o processo abre é o Code-OSS. Fechar essa janela grava o diretório desta cópia e encerra o processo. As páginas locais ainda têm duas abas, Configurações e Logs, até `configuracoes-do-editor`. Configurações reúne chave, com a lista de modelos abaixo da conta, celular, túnel, o atalho da área de trabalho e, por último, a lista de pastas. A run não aparece nessas páginas. Quem dirige a run é o app.

Os HTML desta pasta são o desenho. Para ver a maquete, abra [`index.html`](index.html) no navegador. Esse arquivo aparece com barra e abas. Os dados são fictícios. O processo não abre mais o Chrome nem o Edge como janela.

| Página        | Arquivo                                  | O que mostra                                                                                                     |
| ------------- | ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Configurações | [configuracoes.html](configuracoes.html) | Chave e modelos, celular, túnel, atalho e, por último, a lista de pastas                                         |
| Logs          | [logs.html](logs.html)                   | Ação e erro, o mais recente primeiro. A lista cresce quando chega um registro.                                   |
| Pastas        | [pastas.html](pastas.html)               | Detalhe do bloco: lista, vazia, escolha, gravando, recusa e retirada                                             |
| Chave         | [chave.html](chave.html)                 | Sem chave, validando, gravada, recusada, sem permissão, sem rede, trocar e apagar                                |
| Celular       | [celular.html](celular.html)             | Endereço da casa e segredo, confirmação de gerar outro, gerando                                                  |
| Túnel         | [tunel.html](tunel.html)                 | Desligado, ligando, ligado, caiu e desligar                                                                      |
| Editor        | [editor.html](editor.html)               | Contrato da IDE. O chat fica. A outra metade troca. A barra azul e a busca do centro fazem o que fazem no Cursor |

## Editor

`editor.html` manda sobre o editor. A change `ide` foi repartida, sem corte, em `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor` e `extensoes-do-editor`. A cópia integral da issue 14 está em `openspec/changes/archive/2026-12-09-ide/`. O que a conversa fechou, e o desenho já mostra:

- O Cursor não entrega o chat já aberto nele. A IDE existe para as conversas nascidas neste processo serem as que o celular lista, continua e para, inclusive depois de a janela fechar.
- A barra lateral tem só ícones. A outra metade mostra uma coisa por vez: Arquivos, Worktree, Terminal, Logs, Extensões ou Configurações. Problemas abre nessa mesma metade, porque não há painel inferior.
- A barra azul faz checkout, problemas, ir para a linha, recuo, codificação, fim de linha e linguagem. A lista abre no campo do centro da barra de título.
- `workspace-agent` e o nome da pasta ficam juntos à esquerda da barra. A busca fica no centro. Minimizar, maximizar e fechar ficam à direita. Ctrl e P pesquisa os arquivos da pasta escolhida. Ctrl, Shift e P abre os comandos. O lugar do campo fica reservado: abrir a busca não encolhe a barra nem empurra a janela.
- Configurações, nesta ordem: Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App, Área de trabalho. O tema de ícone de arquivo pinta a lista, a aba aberta e a busca. None deixa só o nome.
- Conta guarda mais de uma conta do Cursor. O clique troca a conta em uso sem sair da outra. Isso substitui o contorno de um atalho da área de trabalho por conta. Detalhes abre a página daquela conta, com o consumo do período lido da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O link Abrir a conta no Cursor é texto azul, com o ícone de abrir fora, e abre cursor.com/dashboard. Se a leitura falhar, a página diz isso e o link fica. A volta é o texto Contas com a seta, sem botão cheio. Sair tira só essa conta. A chave não aparece. Quando os outros modelos esgotam, o chat troca para o Composer e avisa na mesma largura do compositor.
- Repositórios conecta GitHub e GitLab da conta em uso. GitHub aparece ligada e GitLab sem conexão. A chave não aparece. Bitbucket e Azure não entram.
- O login que fica no navegador usa `browser/<id>/` da conta em uso. Entrar, Conectar, o site que a run abre e a página da conta em cursor.com usam esse perfil. O perfil do navegador do sistema fica de fora. Relogar renova a sessão nesse perfil. Sair deixa o perfil no disco. Apagar remove o dessa conta.
- MCP e plugins lista os servidores da conta em uso e os plugins que podem trazer servidor, regra e skill. Cada servidor guarda a conta que entrou e o segredo dela. A run chama só os ligados dessa conta. Sair tira os servidores dessa conta. O comando, o endereço e o segredo não aparecem. Um plugin vem do marketplace, de um repositório ou desta máquina. Esse marketplace é o catálogo de plugins, separado da extensão de editor.
- A busca de extensões consulta o Open VSX. O VS Code guarda as suas em `~/.vscode/extensions` e o Cursor as suas em `~/.cursor/extensions`. Esta IDE não lista essas pastas. A extensão da comunidade entra de novo pelo Open VSX ou pelo `.vsix` que já está na máquina. O marketplace da Microsoft fica de fora. Extensão de API só do Cursor ou só da Microsoft não roda.
- Skills lista as skills do editor, as de cada plugin, as do agente e as da pasta da pessoa. Desligar não apaga o arquivo. A pasta da pessoa começa vazia e ganha skill pelo botão Adicionar skill.
- App reúne cabo, Wi-Fi e túnel, com o mesmo segredo. O túnel começa desligado.
- Área de trabalho grava um lançador desta cópia. Não é um instalador e não é um atalho por conta.
- O chat mostra os mesmos tipos de mensagem do Cursor: markdown, pensamento, plano, pergunta com alternativas e as linhas de ferramenta. O fio rola dentro da metade. A barra da direita é a do Cursor no Dark+: fina, sem trilho, polegar arredondado. Com a run em curso, enviar direciona essa run. O fio mostra Trabalhando, o passo atual e o texto que chega. Parar cancela.
- Cada conversa fica na pasta e na conta em que nasceu. Trocar uma das duas troca as abas e o histórico. O chat novo nasce na pasta escolhida e na conta em uso.
- Fechar a janela guarda as conversas em `conversations.json`, na raiz de `~/.local/share/workspace-agent` (ou `$XDG_DATA_HOME/workspace-agent`). Cada uma traz o id do agente, a pasta, a conta e o fio, sem chave nem segredo. Contas, pastas, modelo, segredo do celular, tokens, MCP e o interruptor das skills ficam em arquivos ao lado, com chave, segredo e token em modo `0600`. O celular lê pela API. Layout, tema, extensões e o arquivo aberto ficam em `editor/`, os dados do Code-OSS desta cópia. Nada disso vai para `~/.config/Cursor` nem para `~/.cursor`. Ao fechar, `janela-do-editor` grava esses arquivos. A continuação com o mesmo agente já salvo continua em `chat-do-editor`.
