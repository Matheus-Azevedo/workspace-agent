# ADR-006 — Espaços e o guia

**Estado:** aceite  
**Data:** 2026-12-16

## Contexto

O [ADR-004](ADR-004-aplicativo-unico.md) fez do produto um aplicativo: uma janela Code-OSS e um runtime Python que sobem e encerram juntos. Dentro dessa janela a pessoa troca a pasta escolhida e a conta em uso. O escopo do runtime é global: `Runs.scope()` lê a pasta de `folders.json` e a conta de `accounts.json` a cada chamada. Os dados da janela ficam num só `editor/`. A escuta da casa ocupa a porta 8765 com um segredo só. Fechar a janela encerra tudo, e `conversations.json` só é gravado nesse momento.

A pessoa trabalha para mais de um cliente, cada um com a sua conta e vários repositórios, por exemplo Neoron e Inova. Trocar de conta no meio da janela permite mandar um prompt na conta errada. Duas janelas ao mesmo tempo não são possíveis: o segundo atalho derruba o runtime que está na 8765. O celular, que conhece uma máquina só, precisa continuar com um endereço e um segredo.

Foi verificado nesta data:

- O `cursor-sdk` 1.5.3 instalado aceita várias raízes numa run local: `LocalAgentOptions(cwd=…, dirs=[…])`. O `cwd` é a raiz principal e também escopa o armazém local do agente. Um `cwd` com mais de um caminho é recusado.
- O lock de instância única do Code-OSS é derivado do `--user-data-dir`. Duas janelas com `--user-data-dir` diferentes convivem. Lançar de novo com o mesmo diretório entrega o pedido à janela que já está aberta e sai com código 0. Um `.code-workspace` passado na linha de comando abre como workspace de várias raízes.
- O celular fala com este processo só por `FoldersClient`, em nove rotas. Elas não carregam pasta na URL, salvo `GET /comandos?pasta=` e o corpo de `POST /runs`.

## Decisão

1. **Espaço.** O que a pessoa abre passa a ser um espaço: id, nome, uma conta fixa e um ou mais diretórios desta máquina. O primeiro diretório é a raiz principal. Exemplos de nome: `workspace-neoron`, `workspace-inova`.
2. **Um aplicativo por espaço.** Cada espaço tem o seu runtime Python e a sua janela Code-OSS, que sobem e encerram juntos, como no ADR-004. Um lock por espaço impede dois runtimes do mesmo espaço. Abrir o mesmo espaço de novo traz a janela que já está aberta.
3. **Escopo constante.** A conta e os diretórios de um runtime são os do espaço e não mudam enquanto ele está no ar. A janela não troca de conta nem de pasta. Trocar de cliente é abrir outro espaço. Editar os diretórios do espaço acontece fora da janela dele, no Início.
4. **Dados por espaço.** Cada espaço grava em `espacos/<id>/`, dentro do diretório desta cópia: conversas, servidores MCP, plugins, repositórios, interruptores de skills, modelo, worktrees e o `--user-data-dir` do Code-OSS, com as extensões. Continuam da máquina: `accounts.json`, os perfis de navegador `browser/<id da conta>/`, as skills da máquina e a pasta `pessoal/`. A skill trazida por um plugin segue o plugin e só existe nos espaços em que ele está instalado.
5. **Início e lançadores.** O atalho geral `workspace-agent`, que `scripts/instalar` grava, deixa de abrir o editor e passa a abrir o Início: um modal com a lista de espaços, Abrir e Novo, em que a pessoa escolhe nome, conta e diretórios. Criar espaço grava o espaço e, na mesma ação, o lançador dele na Área de trabalho e no menu, com `Exec` que abre o editor direto naquele espaço. O Início também tem Editar diretórios, Recriar atalho, as contas da máquina e a conexão do celular. A janela de um espaço mostra o nome dele e uma cor própria na barra de título.
6. **Guia.** Um processo-guia, sem janela, é o dono da porta 8765, do segredo do celular e do túnel. Há um só por máquina, garantido por lock. O celular continua com um endereço e um segredo. O guia lista os espaços como pastas, com o mesmo contrato, e encaminha cada pedido ao runtime do espaço. O espaço que está fechado sobe sem janela quando o celular precisa dele e desce sozinho quando fica ocioso.
7. **Credencial interna.** O runtime de um espaço escuta só em `127.0.0.1`. Toda rota dele, salvo o retorno do login MCP, pede uma credencial interna gerada na subida. O guia troca o segredo do celular por essa credencial ao encaminhar. A chave da plataforma fica só no runtime do espaço: o guia não a lê, e ela não vai ao celular, ao túnel nem ao log.
8. **O celular não muda.** As rotas, os corpos e os códigos que o app em `../cloud-agent` usa continuam idênticos. Nada muda no Android.
9. **Gravação contínua.** O espaço grava `conversations.json` a cada mudança do fio, de forma atômica, e não só ao fechar.
10. **Migração.** Nenhum espaço nasce sozinho: a pessoa cria cada espaço com uma conta e um diretório, e os dados de hoje entram nele sem perda (as conversas daquele par, os servidores MCP, plugins e repositórios da conta, a janela). Os arquivos antigos ficam guardados numa pasta de migração e só saem quando a pessoa descarta.
11. **Celular por todos os espaços.** O app lista as conversas de todos os espaços, agrupadas por espaço, e abre chat novo no espaço escolhido. A lista de modelos é a união dos espaços; a escolha feita no celular vale para chat novo e não muda o modelo do editor; um chat existente continua com o modelo dele.

Este ADR emenda o [ADR-004](ADR-004-aplicativo-unico.md): «um aplicativo» passa a ser «um aplicativo por espaço», e «a janela aberta sem o lançador sobe o mesmo runtime» passa a valer por espaço. Ajusta o [ADR-002](ADR-002-rede-e-segredo.md) e o [ADR-003](ADR-003-tunel-de-saida.md): quem escuta a casa, guarda o segredo e segura o túnel é o guia, e a conexão do celular sai da aba App da janela para o Início. Ajusta o item 2 e o item 3 do [ADR-001](ADR-001-processo-python-sdk.md): o `--user-data-dir` é o do espaço e o agente nasce com `cwd` na raiz principal do espaço e `dirs` nas outras. No [ADR-005](ADR-005-claude-agent-sdk.md), «a conta em uso» passa a ser «a conta do espaço». O resto desses ADR continua.

## Consequências

- O celular vê um espaço onde antes via uma pasta. O nome é o do espaço e o caminho é o da raiz principal. Uma conversa aparece com o nome do espaço em que nasceu.
- O espaço fechado aparece no celular. A primeira ação nele espera o runtime subir, dentro do tempo do app.
- O guia continua no ar depois que a última janela fecha, para o celular alcançar a máquina. O Início tem Encerrar o guia. Subir com a sessão é uma opção do Início, desligada no começo.
- Fechar a janela de um espaço encerra só aquele runtime. Se uma run ainda trabalha, o runtime segue sem janela até ela terminar. O guia e os outros espaços não são tocados.
- Cada espaço aberto custa um Electron e um Python. A ponte do SDK é uma por espaço e conta. O túnel é um só.
- O lançador de cada espaço tem `Exec` com o id do espaço (`scripts/abrir-janela --espaco <id>`). Renomear o espaço reescreve o lançador. Apagar o espaço remove o lançador.
- `scripts/instalar` grava e confere o lançador geral, que abre o Início, e repara os lançadores dos espaços que já existem. Não cria lançador de espaço novo: isso é do Criar espaço.
- As extensões do editor passam a ser de cada espaço. A migração copia as que já estão instaladas.
- `scripts/abrir-janela` deixa de matar o processo que está na 8765. Quem cuida da porta é o guia.
- A ordem das raízes importa para retomar uma conversa: a conversa grava a raiz em que nasceu e volta nela.
- O formato dos lançadores e a cor da barra ficam nos arquivos do espaço. O fork do Code-OSS não precisa mudar para isto.

## Referências

- [ADR-001](ADR-001-processo-python-sdk.md), [ADR-002](ADR-002-rede-e-segredo.md), [ADR-003](ADR-003-tunel-de-saida.md), [ADR-004](ADR-004-aplicativo-unico.md), [ADR-005](ADR-005-claude-agent-sdk.md)
- [02 — requisitos](../02-requisitos.md) (RF-001, RF-002, RF-003, RF-006, RF-007, RF-008, RF-010, RF-011, RNF-005, RNF-006)
- [03 — arquitetura](../03-arquitetura-e-stack.md)
- `openspec/changes/espacos/`
