# Alterações durante a construção

A passagem de proposta dizia para não implementar. O fluxo pedido implementa `tasks.md`. A proposta e o design passam a dizer isso.

Os cenários «O que a janela mostrou» e as frases de `tasks.md` que descreviam a janela quebrada saíram do contrato. O spec ficou assim: a letra sai do lugar do ícone, o rótulo Extension Development Host sai da barra, Logs lista as ações, a barra sem pasta continua `#007ACC`, os modos nascem fechados, Arquivos abre a pasta escolhida, Detalhes tem Trocar e Apagar, e Skills separa as quatro origens.

`/best-of-n` cria um checkout por modelo e não dispara a run. A pasta da pessoa fica em `pessoal/`, no diretório desta cópia, para não misturar com as skills já instaladas.

Welcome, Copilot, Agents, conta Microsoft, marketplace da Microsoft, Outline, Timeline e o rótulo Extension Development Host não entram. `skills-na-run` e `comandos-do-editor` continuam nas changes delas.

## 2026-12-12 — barra do fio

O pytest da barra do Cursor exige a medida de `docs/design/editor.html`: 10 px, trilho transparente e polegar arredondado. A primeira passagem tinha deixado 6 px. O arquivo do desenho não mudou.

## 2026-12-12 — repositórios, MCP e plugins, skills e fio do chat

Entram as tarefas 11 a 14, vistas na janela.

- Repositórios: o desenho mostra uma linha por serviço. A lista passa a ter uma linha por conexão, e cada serviço termina com a linha de conectar mais uma. O estilo continua o das linhas `.account`. Listar os repositórios entra nesta tarefa, porque a frase da aba já promete isso e a lista prova que o token vale.
- Sair continua como as specs anteriores: a conta sai e as conexões, os servidores e as conversas dela deixam a lista e a run; o registro fica para o relogin. Apagar remove do disco.
- MCP: o formulário gravava só o nome e o tipo, sem comando nem endereço, e a run não recebia servidor nenhum. O plugin era só um nome. Isso muda para o que o design descreve.
- Skills: o SDK local não filtra skill por skill e, sem `setting_sources`, a run de hoje não recebe skill nenhuma. As skills ligadas entram por uma ferramenta do processo, sem colar a lista no prompt. Isso cumpre a tarefa 1.1 de `skills-na-run`, que planejava as fontes do SDK.
- Pergunta: o SDK local recusa a pergunta interativa nativa («Interactive questions are not supported in local SDK runs»). A pergunta que segura a run passa a ser uma ferramenta do processo. A entrega ao celular fica em `skills-na-run`, que passa a ler a pergunta pendente desta change.
- Fio: a metade do chat não puxava as linhas da run em curso; só a API do celular puxava. A metade passa a perguntar ao processo enquanto a run corre.
