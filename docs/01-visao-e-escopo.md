# Visão e escopo

**Data:** 2026-12-01  
**Atualizado:** 2026-12-14  
**Estado:** aceite para o primeiro corte

## Por que o processo existe

O que foi construído primeiro é este processo. O app no celular dirige agentes de nuvem. A pasta que está nesta máquina, com arquivo modificado e ainda não commitado, pede outro executor. Este processo é esse executor. O app irmão fala com ele. Os dois projetos andam juntos.

O produto agora é um editor de código integrado com esse app. O processo continua o runtime: chave, pastas, run, comandos, modelo e a API do celular. A janela que sobe com o processo é o Code-OSS. Configurações fica no último ícone dessa janela. `GET /` não é mais a tela do produto. O celular continua cliente do mesmo processo.

## Quem usa

A pessoa que roda o processo no próprio computador e abre o app no próprio celular. A chave da plataforma é a dela e é gravada nesta janela. Não há chave do projeto nem conta compartilhada.

## O que a solução faz

- Abre um aplicativo. A janela Code-OSS e o runtime Python sobem juntos, com `cursor-sdk` (o padrão) e `claude-agent-sdk` (pela conta Claude, ADR-005), ambos locais, e os dados em `editor/`. Configurações fica nessa janela, no último ícone da faixa.
- Guarda as pastas cadastradas nessa janela, por exemplo um repositório da Neoron ou um projeto da Inova. A pessoa escolhe o diretório neste computador.
- Recebe a chave da plataforma nessa janela, confirma com a conta e guarda aqui. O celular não a recebe. A tela Diretório local do app lista os modelos e os pontos. Auto é o padrão. A run local usa a escolha.
- Fechar a janela grava o diretório desta cópia e encerra a janela e o runtime. Minimizar deixa os dois no ar. O atalho da área de trabalho abre esta cópia de novo.
- Mostra o endereço desta máquina na rede da casa e o segredo gerado aqui, para o celular autenticar.
- Liga um túnel de saída, a partir desta janela, para o celular alcançar esta máquina fora de casa.
- Cria um agente novo com `cwd` numa pasta cadastrada.
- Recebe prompt, devolve texto e ferramenta, aceita continuação e cancelamento. A run é dirigida no app.

## Primeiro corte

- Subir e encerrar o processo.
- Aba Configurações para a chave, o celular, o túnel, o atalho da área de trabalho e, por último, a lista de pastas. Os modelos da conta ficam no app. O caminho que não existe nesta máquina não entra. O atalho abre esta cópia do projeto. Fechar a janela encerra o processo.
- Aba Logs para cada ação, cada falha, o retorno e a resposta da run. A chave, o segredo, a URL do túnel e o prompt ficam fora dessa lista.
- Criar agente local, mandar prompt, acompanhar, continuar e cancelar, a partir do app.
- Recusar chamada sem o segredo.
- Manter a chave, o segredo e o token da bridge fora da resposta e do log.

## Fora do primeiro corte

- A evolução da ferramenta é o editor de código integrado ao app. O contrato visual continua `docs/design/editor.html` e a implementação segue esse desenho à risca. A janela é o Code-OSS junto com o runtime. A metade que edita é o workbench. A extensão fica com o chat. A change `ide` e a issue 14 foram repartidas, sem corte, nesta ordem: `janela-do-editor`, `configuracoes-do-editor`, `aplicativo-unico`, `chat-do-editor` e `extensoes-do-editor`. `aplicativo-unico` já pôs a janela e o runtime no mesmo aplicativo. `chat-do-editor` já pôs o chat das conversas nascidas neste processo. `extensoes-do-editor` já pôs a galeria: a busca consulta o Open VSX, a cópia instalada fica em `editor/extensions` e o marketplace da Microsoft fica de fora. A worktree do Cursor fica no chat: `/worktree`, `/apply-worktree`, `/delete-worktree` e `/best-of-n`, com preparação em `.cursor/worktrees.json` e o checkout fora da pasta principal até `/apply-worktree`. A faixa não tem ícone Worktree. No lugar, Source Control é a nativa do Code-OSS e o Visualizador mostra só os arquivos abertos. O desenho `docs/design/editor.html` permanece. O celular continua cliente da mesma API. Depois da casca, `comandos-do-editor` devolve pela lista de comandos a busca, o git além do checkout, o terminal extra, o editor dividido, a formatação, os atalhos e o depurador, sem ícone novo. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`. O Cursor não entrega o chat já aberto nele. As conversas nascidas neste processo são as que o celular lista, continua e para. Cada conversa fica na pasta e na conta em que nasceu. Os detalhes da conta mostram o consumo do período, lido da conta, e abrem a conta no cursor.com com o ícone de abrir fora. A barra do fio é a do Cursor. Quando os outros modelos esgotam, o chat troca para o Composer e o aviso fica na mesma largura do compositor. A galeria de extensões é o Open VSX. As extensões já instaladas no Cursor e no VS Code não aparecem sozinhas. O `.vsix` que já está na máquina instala uma cópia aqui. O marketplace da Microsoft fica de fora. A change `conversa-na-janela` descreveu esse agente na janela pequena e foi retirada: o chat não entra em `GET /`. A run continua no app até o chat do editor.
- Retomar a conversa já aberta no editor do Grok Build.
- Remote Control, pareamento do app de iOS e `/remote`.
- Escolher pasta fora da lista cadastrada.
- Enviar a chave da plataforma ao celular.
- Cloud runtime do SDK. A nuvem continua no app, pela Cloud Agents API.
- A run local já recebe as skills ligadas na aba Skills. A escuta que entrega ao celular a mesma pergunta com opções que o chat do editor mostra continua em `openspec/changes/skills-na-run/`, sem implementação. A tela das opções é do app, na change `pergunta-na-conversa`.

## Onde esta cópia grava

Os dados do editor ficam num diretório só, nesta máquina, fora do repositório editado e fora do Cursor. O caminho é `$XDG_DATA_HOME/workspace-agent` quando a variável existe, e `~/.local/share/workspace-agent` quando não existe. Não é `~/.config/Cursor` nem `~/.cursor`. O chat já aberto no Cursor continua no banco dele.

O processo é dono da raiz. O celular pede pela API e não abre o arquivo.

| Arquivo              | Conteúdo                                                                                                                        | Modo                     |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------ |
| `accounts.json`      | Contas do Cursor, a chave de cada uma e qual está em uso                                                                        | `0600`                   |
| `folders.json`       | Pastas cadastradas e a pasta escolhida                                                                                          | o da umask               |
| `model.json`         | Modelo escolhido                                                                                                                | o da umask               |
| `phone-secret.json`  | Segredo do celular                                                                                                              | `0600`                   |
| `repositorios.json`  | Conexões de GitHub e GitLab por conta do Cursor (várias por serviço), com o usuário de cada uma                                 | `0600`                   |
| `mcp.json`           | Servidores que a run chama, a conta que entrou em cada um, alcance, estado e segredo. A run chama só os ligados da conta em uso | `0600` se houver segredo |
| `skills.json`        | Quais skills estão ligadas, sem o texto da skill                                                                                | o da umask               |
| `conversations.json` | Cada conversa: id do agente, pasta, conta e o fio, inclusive aba fechada. Sem chave nem segredo                                 | o da umask               |
| `browser/<id>/`      | Cookie e login do navegador dessa conta                                                                                         | `0700`                   |

O Code-OSS desta cópia usa `editor/`, dentro desse diretório, como dados do usuário. Aí ficam layout, zoom, tema, ícones, extensões instaladas e os editores abertos. O arquivo aberto volta por esse workbench. O login que fica no navegador vai para `browser/<id>/` da conta em uso: Entrar, Conectar, o site que a run abre e a página da conta em cursor.com. Não usa o perfil do navegador do sistema. Relogar renova a sessão nesse perfil. Sair deixa o perfil no disco. Apagar remove o perfil dessa conta. O contrato está em `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor` e `extensoes-do-editor`.

### Depois de `espacos`

**Estado:** no código, pela change `espacos` ([ADR-006](adr/ADR-006-espacos.md)). Este é o layout de hoje; a tabela acima descreve a raiz da versão anterior, que a migração move para `migracao-<data>/` na primeira subida do guia. Um espaço é uma unidade isolada: um runtime e uma janela Code-OSS (`--espaco <id>`), `Scope` imutável por run, `espaco.lock`, `runtime.json` `0600`, gravação atômica de `conversations.json` e credencial interna em toda rota da escuta local, exceto `/mcp/retorno`. A run abre com `cwd` e `dirs`. O Início (`--inicio`) lista e cria espaços; o guia (`python -m workspace_agent.guia`) é um por máquina, dono da porta 8765, do segredo do celular e do túnel.

| Caminho                                                                                                                                   | Conteúdo                                                                                                                                                                                                                    | Dono                      |
| ----------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| `accounts.json`, `accounts.lock`                                                                                                          | Contas e chaves, sem conta «em uso»                                                                                                                                                                                         | máquina, `0600`           |
| `browser/<id da conta>/`                                                                                                                  | Perfil de navegador da conta                                                                                                                                                                                                | máquina, `0700`           |
| `pessoal/`                                                                                                                                | Skills da pessoa                                                                                                                                                                                                            | máquina                   |
| `phone-secret.json`, `guia.json`, `guia-credencial.json`, `guia.lock`                                                                     | Segredo do celular, descoberta e credencial do guia                                                                                                                                                                         | guia, `0600` nos segredos |
| `inicio/editor/`                                                                                                                          | `--user-data-dir` do Início                                                                                                                                                                                                 | Início                    |
| `espacos/<id>/espaco.json`                                                                                                                | Id, nome, conta, diretórios e cor                                                                                                                                                                                           | espaço                    |
| `espacos/<id>/conversations.json`, `mcp.json`, `plugins/`, `repositorios.json`, `skills.json`, `model.json`, `modelos.json`, `worktrees/` | O que hoje fica na raiz, só deste espaço; `modelos.json` é a lista lida da conta                                                                                                                                            | espaço                    |
| `espacos/<id>/editor/`                                                                                                                    | `--user-data-dir` e `extensions/` da janela do espaço                                                                                                                                                                       | espaço                    |
| `claude-spend.json`, `claude-spend.lock`                                                                                                  | Gasto estimado por conta Claude e mês UTC, somado ao fim de cada resposta; da máquina, gravado com lock                                                                                                                     | máquina                   |
| `espacos/<id>/claude/`                                                                                                                    | `CLAUDE_CONFIG_DIR` do espaço Claude: transcrições das sessões; sai com Apagar espaço                                                                                                                                       | espaço                    |
| `contas-claude/<id>/`                                                                                                                     | `CLAUDE_CONFIG_DIR` de uma conta `claude-extension` com pasta própria (`configDir: contas-claude/<id>`), modo `0700`: login e sessões ficam aí, gravados pela extensão; o app só cria a pasta e a Apagar conta não a remove | máquina                   |
| `espacos/<id>/runtime.json`, `espaco.lock`                                                                                                | Porta local e credencial do runtime no ar                                                                                                                                                                                   | espaço, `0600`            |
| `migracao-<data>/`                                                                                                                        | Os arquivos antigos da raiz e `indice.json`, até a pessoa criar os espaços que os adotam ou descartar                                                                                                                       | máquina                   |

## O que `configuracoes-do-editor` deixou no código

**Data:** 2026-12-12. O `src/` desta change ainda espera o commit de `prosseguir`.

- Configurações é o último ícone da faixa. As abas são Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App e Área de trabalho. Cada uma grava no diretório desta cópia. Tema, zoom e layout ficam em `editor/`.
- `GET /` diz que a janela é o editor. Não desenha mais Configurações e Logs. O processo continua dono de contas, pastas, modelo, segredo do celular, túnel e da API do celular.
- A aba App mostra o segredo do celular. A chave da plataforma, o token e o segredo de MCP não aparecem.
- A troca para o Composer, sem o sinal do período, fica bloqueada. O fio do chat não entra nesta change.
- A aba Skills separa editor, plugin, agente e a pasta da pessoa. O editor vem de `~/.cursor/skills-cursor`, o plugin de `~/.cursor/plugins/cache` e o agente de `~/.agents/skills`. A pasta da pessoa fica em `pessoal/` neste diretório, começa vazia, e Adicionar skill cria o arquivo ali. Desligar não apaga o arquivo. A escolha do ícone grava `editor/` e o workbench aplica o tema. Material Icon Theme e VSCode Icons pintam quando a extensão está em `editor/extensions`.
- A galeria de extensões já está no código. As skills na run e os comandos do editor continuam em `skills-na-run` e `comandos-do-editor`. A busca aponta para o Open VSX, sem o marketplace da Microsoft.

## O que `aplicativo-unico` deixou no código

**Data:** 2026-12-12. O `src/` desta change ainda espera o commit de `prosseguir`. A decisão está no ADR-004.

- O que a pessoa abre é um aplicativo. `scripts/abrir-janela` sobe a escuta e a janela Code-OSS no mesmo tempo de vida. A escuta responde antes de a janela ser lançada. Minimizar deixa os dois no ar. Fechar grava o diretório desta cópia e encerra a janela e o runtime.
- Se a janela abrir sem esse lançador, a extensão sobe o mesmo runtime com `WORKSPACE_AGENT_JOINED=1` e, ao fechar, pede o encerramento na escuta em `127.0.0.1`. Não abre uma segunda janela.
- O runtime usava só `cursor-sdk`, local, com `cwd` numa pasta cadastrada. Nesta entrega não entrou outro SDK; o `claude-agent-sdk` veio depois (ADR-005). Os gits continuam separados: este repositório e `Remote-Agent/code-oss`.
- O celular continua na mesma API, com o mesmo segredo. A bridge e o túnel ficam em `127.0.0.1`. A chave não vai para a resposta nem para o log.
- O desenho permanece o de `docs/design/editor.html`. Faixa, metades, listagem de Arquivos e Configurações no último ícone não mudaram.
- O chat das conversas deste processo já está no código. A galeria também. As skills na run e os comandos continuam em `skills-na-run` e `comandos-do-editor`.

## O que `chat-do-editor` deixou no código

**Data:** 2026-12-12. O `src/` desta change ainda espera o commit de `prosseguir`.

- A metade do chat mostra as conversas nascidas neste processo. Abas, histórico, modos Agente, Plan, Debug e Ask, e o seletor de modelo com busca, Auto e os parâmetros do modelo marcado. A faixa, as metades, a listagem de Arquivos, as abas de Configurações e `docs/design/editor.html` não mudaram.
- Com a run em curso na conversa em foco, enviar chama `steer` dessa run. O fio mostra Trabalhando, o passo atual e o texto que chega. Parar cancela só essa conversa. Se a conta recusar o `steer`, a tela diz que a mensagem não entrou. Noutra aba, enviar abre outro agente e outra run (201); a anterior continua.
- Quando os outros modelos do período esgotam, o modelo nomeado passa ao Composer e o aviso fica na mesma largura do compositor. Mais uso abre a página de gasto. Se Auto, Composer e os outros esgotam, a run nomeada não começa.
- Cada conversa fica na pasta e na conta em que nasceu. Trocar pasta ou conta troca as abas e o histórico. Sair deixa os fios no disco. Apagar tira os dessa conta.
- Fechar grava `conversations.json` na raiz da cópia: id do agente, pasta, conta e o fio, inclusive aba fechada, sem chave, segredo ou token. O arquivo aberto continua em `editor/`. O celular lista, continua e para essas conversas pela mesma API. Ao subir de novo, a continuação chama `resume` com o agente gravado. O chat já aberto no Cursor não entra.
- A pergunta com alternativas aparece no chat. A escuta que entrega essa pergunta ao celular não entra aqui: fica em `skills-na-run`.
- O runtime continua Python e `cursor-sdk`, local. Cada conta e cada pasta usam o seu cliente. A bridge segue em `127.0.0.1`. A chave não vai para o celular nem para o log.
- A galeria já consulta o Open VSX. As skills na run e os comandos continuam em `skills-na-run` e `comandos-do-editor`.

## O que `extensoes-do-editor` deixou no código

**Data:** 2026-12-12. O `src/` desta change ainda espera o commit de `prosseguir`.

- A metade Extensões mostra a busca «Buscar extensões no Open VSX», Instaladas e Recomendadas. Cada item tem marca, nome, uma linha e o estado Ativa ou o botão Instalar. Os nomes do desenho continuam fictícios, só em `docs/design/editor.html`. A faixa, as metades, a listagem de Arquivos, as abas de Configurações e o chat não mudaram.
- A busca e as recomendadas consultam `https://open-vsx.org`. O marketplace da Microsoft não é consultado. A lista instalada lê só `editor/extensions`, dentro do diretório desta cópia. `~/.cursor/extensions` e `~/.vscode/extensions` não entram sozinhas nessa lista.
- O `.vsix` que já está numa dessas pastas instala uma cópia em `editor/extensions` e não escreve de volta. A extensão da API pública que também está no Open VSX entra por esse registro. Pacote com API só do Cursor ou só do VS Code da Microsoft não é gravado e não fica Ativa.
- Plugin de MCP, regra e skill continua na aba MCP e plugins. A origem «marketplace» dessa aba segue o catálogo de plugins.
- Material Icon Theme e VSCode Icons pintam a árvore quando o pacote está em `editor/extensions`. Minimal (Cursor) e Seti (Cursor) continuam sem pacote extra. A prévia da aba Temas permanece.
- O runtime continua Python e `cursor-sdk`, local. Nesta entrega não entrou outro SDK. Os dois gits continuam separados. A escuta da galeria fica em `127.0.0.1`. A chave não vai para o celular nem para o log.
- As skills na run e os comandos do editor continuam em `skills-na-run` e `comandos-do-editor`.

## O que `revisao-e-melhorias` deixou no código

**Data:** 2026-12-12. O `src/` desta change ainda espera o commit de `prosseguir`. O pytest espera a palavra `testar`.

- A worktree identifica os `.git` na pasta escolhida e nas subpastas. O checkout fica fora da pasta principal. `/worktree`, `/apply-worktree`, `/delete-worktree` e `/best-of-n` ficam no chat. A faixa tem a Source Control nativa do Code-OSS no lugar do antigo painel Worktree. Com vários repositórios, `/worktree nome` escolhe qual. `/best-of-n` dá um checkout a cada modelo e não dispara a run. A preparação lê `.cursor/worktrees.json`. As linhas do desenho continuam fictícias.
- Arquivos e Source Control ocupam a metade esquerda inteira. Abrir um arquivo leva ao Visualizador, que mostra só o editor. A pasta escolhida abre pelo caminho.
- Instaladas, Recomendadas e a busca mostram a imagem da ficha no Open VSX. A busca continua em `https://open-vsx.org`. A lista não lê `~/.cursor/extensions` nem `~/.vscode/extensions`.
- À esquerda da barra ficam `workspace-agent`, o fio e o nome da pasta. O centro diz «Pesquisar arquivos por nome». Ctrl e P usa esse texto. Ctrl e +, Ctrl e - e Ctrl e 0 mudam o tamanho da janela. O rótulo Extension Development Host não entra.
- Logs, em `GET /editor/logs`, lista a ação mais recente primeiro, sem chave, segredo, URL do túnel nem prompt.
- A barra de estado fica em 22 px e `#007ACC`. Problemas abre na metade da esquerda. Os itens de checkout, linha, recuo, codificação, fim de linha e linguagem são os do workbench quando há editor.
- Os modos do chat nascem fechados. O fio desenha markdown, pensamento, plano, pergunta e ferramenta. O aviso de limite fica na largura do compositor. O modelo marcado mostra os parâmetros (Fast, Context, Effort, Model). Context Usage, Voice Input e Start voice chat seguem o compositor do Cursor. Com os dois bolsos cheios, Auto ainda envia; o modelo nomeado não.
- Detalhes lê o consumo do período na conta do Cursor (plano, preço, renovação, percentagens e uso sob demanda) ou diz «Não leu o consumo.». Enquanto lê, mostra um indicador. O link azul e o bloco Trocar e Apagar ficam, sem a chave. O tema escolhido em Temas é o que a janela abre.
- Skills separa editor, plugin, agente e a pasta da pessoa em `pessoal/`. Adicionar skill cria o arquivo. Desligar não apaga. A run lê `skills.json` e recebe as ligadas por uma ferramenta do processo; a desligada fica fora.
- Repositórios liga várias contas do GitHub e do GitLab na mesma conta do Cursor. Cada conexão mostra o usuário, tem o próprio Desconectar e lista os repositórios com o próprio token. O desenho mostra uma linha por serviço; a lista passa a ter uma linha por conexão.
- MCP e plugins pesquisam, removem, adicionam servidor (comando ou endereço) e plugin (marketplace, repositório ou esta máquina). A linha mostra estado e ferramentas. Entrar faz o login no perfil `browser/<id>`. A run chama só os servidores ligados da conta em uso. Stdio com `npx`/`node` resolve para o Node do nvm (ou da cópia do instalar) e expande `${PLUGIN_DATA}`, sem depender do PATH da sessão.
- O fio do chat cobre o markdown completo, imagem gerada, pergunta que segura a run, plano com contagem pelo estado, pensamento, ferramentas com verbo e diff, atualização com a run em curso, Copiar e citação arquivo:linha.
- `skills-na-run` continua só a escuta que entrega a pergunta ao celular. A pergunta que segura a run já nasce aqui. `comandos-do-editor` continua o que a lista de comandos deve devolver, sem ícone novo. Welcome, Copilot, Agents, conta Microsoft, marketplace da Microsoft, Outline e Timeline não entram.
- Os dois gits continuam separados. A bridge fica em `127.0.0.1`. A chave não vai para o celular nem para o log.

## O que `chat-cursor-runs-ecra-e-velocidade` deixou no código

**Data:** 2026-12-14. O `src/` desta change ainda espera o commit de `prosseguir`. O pytest espera a palavra `testar`.

- A run entrega a cada MCP stdio o ambiente da sessão gráfica do processo; o `env` gravado no servidor sobrescreve só as chaves que define. `probe_stdio` e a run veem o mesmo mapa. Nada disso vai para `mcp.json`, tela ou log.
- Com uma run em curso, outra aba (ou `POST /runs`) abre outro agente com 201. Steer continua na conversa em foco. Parar cancela só essa. Cada agente usa o cliente da sua conta e pasta.
- O comando `/` no fio é o chip amarelo do Cursor; os links usam `textLink` sem sublinhado em repouso. `docs/design/editor.html` acompanha. O compositor continua `textarea` (sem chip enquanto digita).
- A bridge do mesmo slot (conta+pasta) continua reutilizada enquanto viva. Medição de velocidade Cursor vs esta cópia fica na verificação manual.

## O que `janela-do-editor` já deixou no código

**Data:** 2026-12-10. O `src/` desta change ainda espera o commit de `prosseguir`.

- O processo procura `code-oss` e sobe com `--user-data-dir` em `editor/` e `--extensionDevelopmentPath` em `editor-extension/`.
- A saída desse processo grava a raiz do diretório e encerra o runtime.
- `accounts.json` guarda as contas. Um `platform-key.json` que ainda seja o único arquivo da chave é adotado nesse caminho no arranque sem caminho explícito.
- Cada conta tem `browser/<id>/`, modo `0700`. Relogar conserva o que está no perfil. Sair tira a conta da lista e deixa perfil, conversas, servidores e tokens. Apagar remove o perfil e esses dados dessa conta.
- Ao fechar, a raiz cria `repositorios.json`, `mcp.json`, `skills.json`, `model.json` e `conversations.json` quando ainda não existem. A conversa gravada sai da memória da run e não leva a chave. O celular continua em `GET /conversas` e não abre o arquivo.
- `GET /` era Configurações e Logs. `configuracoes-do-editor` tirou essa tela. O chat não está nessa rota.
- Zoom, painéis, cores e a lista de comandos estão em `src/workspace_agent/editor_shell.py` e em `editor-extension/`. O código do workbench está em `Remote-Agent/code-oss`: a barra de título desse código mostra `workspace-agent`, a pasta e «Pesquisar arquivos por nome». A faixa tem Arquivos, Visualizador, Source Control, Terminal, Logs, Extensões e Configurações no fim. A metade da esquerda troca o painel inteiro. Abrir um arquivo leva ao Visualizador. A metade do chat fica ao lado, na mesma largura, e não sai. O comando `code-oss` sobe o build desse código, do ramo `workspace-agent` de `Matheus-Azevedo/vscode`.
- As abas de Configurações passaram para o editor em `configuracoes-do-editor`. O fio do chat passou para `chat-do-editor`. A busca no Open VSX passou para `extensoes-do-editor`. As skills na run continuam em `skills-na-run`.

## O que `claude-na-run` deixou no código

- `accounts.json` e `espaco.json` ganham `provider` (`cursor` ou `claude`); ausente vale `cursor`, sem migração. O provedor do espaço é o da conta e não muda. O runtime sobe com uma porta só, escolhida por ele. A conta Claude pode ter `adminKey`, opcional, no mesmo `accounts.json` (`0600`): só serve para ler o gasto da organização, fica fora da run, do celular, de Logs e das conversas, e sai com Apagar e Sair.
- Custo: a run Claude cobra pela API da Anthropic (créditos do Console), não pelo plano do claude.ai; o login do claude.ai está fora de escopo. Detalhes mostra o gasto estimado das runs da conta no mês UTC, somado em `claude-spend.json` (dois espaços da mesma conta somam junto), e, com a chave Admin, o gasto da organização.
- O binário do Claude Code vem no wheel do `claude-agent-sdk`; o README e `scripts/instalar` (versão 0.2.195) tratam disso.
- Segurança: a run Claude NÃO carrega settings da pasta (`setting_sources=[]`). Um repositório clonado poderia definir `ANTHROPIC_BASE_URL` ou hooks no `.claude/settings.json`. `CLAUDE.md` e `AGENTS.md` entram por `append` do prompt; hooks e `.claude/agents` da pasta não valem. O `~/.claude` da pessoa não é carregado.
- Skills: num espaço Claude, a aba tem o grupo Claude (lido de `~/.claude`) e o interruptor «Regras do Cursor na run Claude», gravado em `skills.json` como `cursorRules: false` quando desligado.
- MCP e plugins: o catálogo do espaço Claude é `anthropics/claude-plugins-official`; os plugins instalados ficam em `espacos/<id>/plugins/claude/<nome>/`. «Trazer de outro espaço» copia servidores adicionados à mão (sem `secret`, `oauth` nem `Authorization`) e plugins, desligados, sem mexer na origem.
- O menu `/` e a expansão seguem o provedor: o espaço Claude lê também `.claude/commands` e as skills da pasta.

## O que `claude-extensao` deixou no código

- Quarto provedor, `claude-extension` ([ADR-007](adr/ADR-007-extensao-claude.md)): `accounts.json` e `espaco.json` guardam `provider: "claude-extension"`; a conta é `{id, name, provider, configDir}`, sem `key`, `email`, `adminKey` nem `label`. `configDir` é `default` (o `~/.claude` da máquina, no máximo uma conta assim) ou `contas-claude/<id>` (pasta própria, `0700`, na raiz de dados). Conta pronta deixa de ser «tem chave».
- O chat do espaço é a extensão `Anthropic.claude-code`, instalada do Open VSX no pacote da plataforma, sempre na última versão estável, em `espacos/<id>/editor/extensions/`, como aba do editor travada na metade direita. O app não faz login nem guarda credencial da Anthropic: o login é na extensão. A janela leva `CLAUDE_CONFIG_DIR` da conta e tira `ANTHROPIC_API_KEY` e `ANTHROPIC_AUTH_TOKEN`.
- O celular lista e lê as conversas da extensão, só leitura, de `<pasta da conta>/projects/` (os `*.jsonl` do diretório do espaço), só texto, pensamento e nome e estado da ferramenta, com limpeza de segredo. Criar, mandar e cancelar respondem `409` («somente leitura»). Não há `ClaudePort`, `Runs`, gasto estimado nem chave Admin nesse espaço.
- Workspace Trust fica no comportamento padrão: banner de Restricted Mode e «Trust»; o app não grava confiança.

## Glossário

| Termo        | Significado                                                                     |
| ------------ | ------------------------------------------------------------------------------- |
| Pasta        | Diretório já existente nesta máquina. O `cwd` do agente local                   |
| Agente local | Handle do SDK com id `agent-…`, criado por este processo                        |
| Segredo      | Credencial deste processo para o celular. Não é a chave da plataforma           |
| Bridge       | Processo do SDK em `127.0.0.1`. O celular não fala com ela                      |
| Túnel        | Ligação de saída que este processo segura. O celular fora de casa entra por ela |
