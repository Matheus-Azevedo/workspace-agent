# Alterações durante a construção

A passagem de proposta dizia para não implementar. O fluxo pedido implementa `tasks.md`. A proposta e o design passam a dizer isso.

Os cenários «O que a janela mostrou» e as frases de `tasks.md` que descreviam a janela quebrada saíram do contrato. O spec ficou assim: a letra sai do lugar do ícone, o rótulo Extension Development Host sai da barra, Logs lista as ações, a barra sem pasta continua `#007ACC`, os modos nascem fechados, Arquivos abre a pasta escolhida, Detalhes tem Trocar e Apagar, e Skills separa as quatro origens.

`/best-of-n` cria um checkout por modelo e não dispara a run. A pasta da pessoa fica em `pessoal/`, no diretório desta cópia, para não misturar com as skills já instaladas.

Welcome, Copilot, Agents, conta Microsoft, marketplace da Microsoft, Outline, Timeline e o rótulo Extension Development Host não entram. `skills-na-run` e `comandos-do-editor` continuam nas changes delas.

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
