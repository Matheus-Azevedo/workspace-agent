# Alterações durante a construção

## 2026-12-30 — tema e faixa ao reiniciar

A faixa perdia a ordem e trazia de volta itens ocultos, às vezes. O `pinRail` do fork gravava os pins no perfil e também no workspace. O editor apaga a cópia do workspace a cada início e outra vez quando cria o serviço de layouts nomeados. Se as extensões demoravam, o `pinRail` recriava a cópia depois dessa limpeza, a barra passava a gravar só nela e o início seguinte voltava aos pins velhos do perfil. Agora os pins ficam só no perfil, que é próprio de cada espaço, e o `pinRail` não reescreve ordem, ocultos nem itens ainda não registrados: põe o que falta do núcleo e deixa Configurações no fim.

O tema se perdia por dois caminhos. `ensure_editor_dir` lia `settings.json` como JSON puro; com um comentário, regravava o arquivo inteiro com o padrão. E abrir Configurações gravava de novo o tema da aba, que só conhece três: qualquer outro virava Dark+. A leitura passa a aceitar comentário e vírgula sobrando, o arquivo ilegível fica como está, e abrir a aba só preenche o que nunca foi escolhido. Quando o runtime regrava o arquivo, os comentários saem; as escolhas ficam.

## 2026-12-30 — Início na janela inteira

A página do Início parava em 880 px e deixava o resto da janela vazio. A lista de espaços e a de contas passam a cartões que preenchem a largura, e em tela larga a página inteira aumenta na mesma proporção. Os formulários e a página Celular ficam no centro, em até 760 px, para a leitura. A janela abre maximizada, e não em tela cheia, para a barra de título continuar à mão. O editor restaura o último modo gravado e só usa `window.newWindowDimensions` quando não há nada gravado; por isso o runtime troca o modo em `globalStorage/storage.json` antes de abrir o Início, sem mexer no resto do arquivo. Quem tira a janela do modo maximizado volta a vê-la maximizada na abertura seguinte.

O fork ainda travava essa janela em 1200×800, sem redimensionar nem maximizar (`windowImpl.ts`, de 2026-12-19), e ignorava o modo gravado. A trava saiu: a janela do Início abre maximizada e muda de tamanho como as outras.

## 2026-12-14 — Node/npx dos MCP stdio

A janela sobe sem Node no PATH (arranque da sessão gráfica). Plugins como `devtools-for-agents` trazem `command: npx` e `${PLUGIN_DATA}`; o probe/run falhavam ou pediam ajuste manual (chrome-devtools). A cópia passa a achar o Node no nvm ou em `~/.local/share/workspace-agent/node/`, gravar caminho absoluto, expandir `${PLUGIN_DATA}` / `${PLUGIN_ROOT}` / `${CLAUDE_PLUGIN_ROOT}`, e meter o `bin` do Node no PATH do env do stdio. Vale ao adicionar servidor, ao registar plugin, no probe (`_check`) e em `run_config` (run e probe). HTTP/OAuth (Atlassian) não muda. Comando, env e segredo continuam fora da tela e do log.

A passagem de proposta dizia para não implementar. O fluxo pedido implementa `tasks.md`. A proposta e o design passam a dizer isso.

Os cenários «O que a janela mostrou» e as frases de `tasks.md` que descreviam a janela quebrada saíram do contrato. O spec ficou assim: a letra sai do lugar do ícone, o rótulo Extension Development Host sai da barra, Logs lista as ações, a barra sem pasta continua `#007ACC`, os modos nascem fechados, Arquivos abre a pasta escolhida, Detalhes tem Trocar e Apagar, e Skills separa as quatro origens.

`/best-of-n` cria um checkout por modelo e não dispara a run. A pasta da pessoa fica em `pessoal/`, no diretório desta cópia, para não misturar com as skills já instaladas.

Welcome, Copilot, Agents, conta Microsoft, marketplace da Microsoft, Outline, Timeline e o rótulo Extension Development Host não entram. `skills-na-run` e `comandos-do-editor` continuam nas changes delas.

## 2026-12-13 — Instalar e fim da página antiga

- O atalho da área de trabalho estava certo e não abria nada. O runtime achava `~/.local/bin/code-oss`, um wrapper feito à mão que chama `../code-oss/scripts/code.sh`; o `code.sh` usa `node` para ler o `product.json`, e o `node` do nvm não está no `PATH` da sessão gráfica. O `code.sh` morria, a janela terminava e o runtime encerrava junto, sem aviso, porque `Terminal=false`. Quem clona o projeto também não tem o wrapper.
- O botão Criar atalho passa a ser Instalar, com modal: pergunta, lista os passos e os que pedem senha, e corre `scripts/instalar --app` em segundo plano. O mesmo script é a primeira instalação no terminal. Pelo botão, dependências, compilação e Electron só são verificados, para não recompilar por baixo da janela aberta.
- O runtime lança o Electron compilado direto, sem `node`, e `abrir-janela` grava log e notifica.
- O `.venv` desta máquina foi criado com `uv` e não tem `pip`, e o sistema não tem `python3-venv`. O script usa `uv pip` quando falta `pip` e pede `python3-venv` só quando vai criar o `.venv`.
- A página antiga da escuta local sai. `/pulso` só era aberto pelo script dessa página, e `window_left()` sai junto. Desligar túnel e Instalar cloudflared, que só existiam nela, passam para a aba App. A `HomeListener` não muda.
- Ao reescrever os testes do túnel apareceu uma terceira função que só a página antiga tinha: o endereço de fora, com Copiar endereço, e o aviso de queda. Sem ela, o túnel ligava e o celular não tinha endereço. Passa para a aba App, como pede o ADR-003.
- `docs/design/editor.html` e `docs/design/configuracoes.html` continuam com «Criar atalho»: o desenho não muda. O rótulo diverge só aí, por pedido explícito.
- A página antiga conferia a chave na conta antes de gravar. A aba Conta grava sem essa conferência, como já fazia; a remoção não muda o que a janela faz.

## 2026-12-13 — stream do fio

- O `_join_answer` tratava cada token como mensagem completa: token que já aparecia no texto sumia («o gato e o cão» virava «o gato e cão») e cada token custava uma busca no texto inteiro. O pedaço do stream passa a concatenar tal como veio.
- O `wait=1` refazia o documento inteiro (todo o markdown do fio) a cada 16 ms, com o lock da escuta preso; num fio de ~120 KB isso custava ~28 ms por volta. E esperava a mudança seguinte mesmo com texto novo já pronto. A espera passa a acordar no aviso da porta e responde na hora ao cliente atrasado.
- A resposta levava o fio inteiro e o webview fazia `innerHTML` de tudo a cada token. Passa a levar só o sufixo de blocos que mudou (~6 KB em vez de ~126 KB no mesmo fio) e o webview troca só esses nós.
- A saída do shell em tempo real continua de fora.

## 2026-12-12 — barra do fio

O pytest da barra do Cursor exige a medida de `docs/design/editor.html`: 10 px, trilho transparente e polegar arredondado. A primeira passagem tinha deixado 6 px. O arquivo do desenho não mudou.

## 2026-12-12 — tema, carregamento e consumo da conta

A janela sobe com `--extensionDevelopmentPath`, e o `workbenchThemeService` do Code-OSS, nesse modo, trocava o tema de cor por um da extensão em desenvolvimento, só em memória. Como a extensão traz Cursor Dark e Cursor Light, toda abertura vinha em Cursor Dark, com `Dark+` gravado. O fork deixa de fazer essa troca para o tema de cor.

O consumo nunca era lido: nada ligava a função `usage`. `usage.py` troca a chave em `/auth/exchange_user_api_key` por um token de acesso e lê `DashboardService/GetCurrentPeriodUsage` e `GetPlanInfo`, o mesmo período do painel do Cursor. A leitura corre em segundo plano com cache de 60 s; enquanto lê, Detalhes mostra o indicador e a aba pergunta de novo. A chave não entra no documento. O primeiro balde chama-se «modelos Grok» quando a conta devolve modelos Grok nele, senão «Auto e Composer». Configurações mostra o indicador até chegar o primeiro documento.

## 2026-12-12 — Source Control nativa e Visualizador

O painel Worktree da faixa era, no pedido, a Source Control. Ele sai, com `worktree.html` e as ações de git que tinham começado a copiar o SCM. No lugar entra a Source Control nativa do Code-OSS. Arquivos e Source Control passam a ocupar a metade esquerda inteira, e abrir um arquivo leva ao novo ícone Visualizador, que mostra só o editor. Sem arquivo aberto, fica a marca vazia do editor. Com isso, o recolhimento da listagem e a largura guardada de Arquivos (2.1 e parte da 8.1) deixam de valer: não há editor ao lado para recolher. Os comandos de worktree no chat continuam. Conferido na janela: Arquivos 775 px sem editor, Source Control 775 px, e o clique num arquivo abre o Visualizador com a aba do arquivo.

## 2026-12-12 — painel Worktree como o do Cursor (substituído)

A lista só com nome do repo e do checkout não cumpre a aba. `Worktrees.panel` e `worktree.html` passam a mostrar branch, staged (o que sobe no commit), changes e untracked com +/−, os worktrees git de cada repo, e Criar / Aplicar / Remover. Clicar no arquivo abre. Conferido na janela com a pasta Projetos (7 repos; `code-oss` com Changes (8)). A Agents Window continua de fora. Issue 21 espelhada.

## 2026-12-12 — worktree acha .git nas subpastas

`_main` só aceitava `.git` na raiz da pasta escolhida. Pastas como um monorepo ou um diretório de projetos (ex.: vários `.git` em subpastas) apareciam vazias. A Worktree passa a percorrer a pasta e as subpastas, listar cada repositório e operar o checkout no repositório certo. Com vários, `/worktree` sem nome pede o nome; com um só, segue direto.

## 2026-12-12 — repositórios, MCP e plugins, skills e fio do chat

Entram as tarefas 11 a 14, vistas na janela.

- Repositórios: o desenho mostra uma linha por serviço. A lista passa a ter uma linha por conexão, e cada serviço termina com a linha de conectar mais uma. O estilo continua o das linhas `.account`. Listar os repositórios entra nesta tarefa, porque a frase da aba já promete isso e a lista prova que o token vale.
- Sair continua como as specs anteriores: a conta sai e as conexões, os servidores e as conversas dela deixam a lista e a run; o registro fica para o relogin. Apagar remove do disco.
- MCP: o formulário gravava só o nome e o tipo, sem comando nem endereço, e a run não recebia servidor nenhum. O plugin era só um nome. Isso muda para o que o design descreve.
- Skills: o SDK local não filtra skill por skill e, sem `setting_sources`, a run de hoje não recebe skill nenhuma. As skills ligadas entram por uma ferramenta do processo, sem colar a lista no prompt. Isso cumpre a tarefa 1.1 de `skills-na-run`, que planejava as fontes do SDK.
- Pergunta: o SDK local recusa a pergunta interativa nativa («Interactive questions are not supported in local SDK runs»). A pergunta que segura a run passa a ser uma ferramenta do processo. A entrega ao celular fica em `skills-na-run`, que passa a ler a pergunta pendente desta change.
- Fio: a metade do chat não puxava as linhas da run em curso; só a API do celular puxava. A metade passa a perguntar ao processo enquanto a run corre.

## 2026-12-30 — página API no Início

O Início não mostrava o que o celular pedia nem por que um pedido falhava. A página API lê do guia uma lista que fica só na memória (`api_log.py`) e recomeça quando ele sobe. O contrato com o app não muda. Por onde o pedido veio sai do endereço de origem e, em 127.0.0.1, do cabeçalho `Cf-Ray` que o cloudflared acrescenta; é só informação, quem decide a entrada continua a ser o segredo. A distinção entre túnel e cabo ainda não foi conferida com um túnel ligado. O detalhe de um pedido abre logo abaixo da linha, e não no fim da lista como no esboço, porque com 200 linhas ficaria fora da vista.

## 2026-12-30 — tetos na escuta da casa

A revisão das rotas do celular mostrou que um pedido sem segredo fazia o guia guardar o corpo inteiro, que uma conexão parada nunca caía e que não havia limite de recusas nem de registros. `home_server.py` põe os tetos. As rotas e as respostas que o app já recebe não mudam; 400, 413, 429 e 500 aparecem só onde antes a conexão caía ou o abuso passava. Ficam para outra change, porque mexem no app: 404 e 405 no lugar do 204, id por envio, versão da API e HTTPS no Wi-Fi.

## 2026-12-30 — contrato do celular na versão 1

Entram os quatro pontos que a revisão das rotas deixou para depois, junto com a change `contrato-cifrado` do `cloud-agent`: envio com id, códigos corretos, erro em JSON com `/v1` e HTTPS no Wi-Fi. A decisão está no ADR-009. O 204 para rota desconhecida sai também das rotas sem prefixo, porque parecia sucesso. `cryptography` passa a dependência direta. Na página API, um pedido do Wi-Fi sem cifra aparece como «Wi-Fi sem cifra».

## 2026-12-30 — a página API cabe na janela

Com a lista cheia, a página API passava da altura do monitor. Ela passa a ter a altura da janela, e quem rola são as duas listas, com o cabeçalho parado. As linhas de Rotas ficam mais baixas, para as onze caberem num monitor de 1920×1080. Abaixo de 1240 px de largura os cartões ficam um embaixo do outro e a página rola.

O menu lateral do Início também passa a ter a altura da janela e fica parado quando a página rola. Antes ele crescia com o conteúdo, e «Guia no ar» mudava de altura entre Espaços e as outras páginas.

## 2026-12-30 — a página Celular no padrão do Início

Celular era a única página sem título, numa coluna central e com os botões à esquerda. Passa a ter o cabeçalho das outras e três cartões: Cabo e Wi-Fi, Túnel e Guia. Cada um mostra o estado dele, e os avisos aparecem dentro do cartão a que se referem. As ações e as confirmações não mudam. O endereço da casa ganha Copiar.

## 2026-12-30 — as páginas do Início rolam do mesmo jeito

Com muitos espaços, só Espaços rolava a janela inteira: a barra de rolagem estreitava a página e o menu tremia no fim. O Início passa a ter sempre a altura da janela, e só o conteúdo ao lado do menu rola, com o espaço da barra reservado. O título fica no mesmo ponto nas quatro páginas, e trocar de página começa do alto.

Espaços ainda passava da janela com sete espaços. O caminho do diretório fica numa linha, com `~` no lugar da pasta pessoal e o inteiro no `title`, e «Dados da versão anterior» sem conversa a trazer ocupa uma linha. Quando a lista não cabe mesmo assim, o título e os botões da página ficam à vista.
