## Why

Hoje a pessoa abre uma cópia com uma janela e troca a pasta e a conta por dentro. O escopo do runtime é global: `Runs.scope()` lê a pasta escolhida em `folders.json` e a conta ativa em `accounts.json` a cada chamada. Trocar de conta no meio da janela permite mandar um prompt na conta errada. Duas janelas ao mesmo tempo não são possíveis: `scripts/abrir-janela` mata o runtime que está na porta 8765. As conversas só vão ao disco quando a janela fecha.

A pessoa trabalha para mais de um cliente, cada um com uma conta e vários repositórios. Esta change troca «uma cópia, uma janela, pasta e conta escolhidas por dentro» por espaços: perfis isolados, abertos por atalhos, com um processo-guia que mantém um só endereço para o celular. A decisão está no ADR-006.

Rastreio: RF-001, RF-002, RF-003, RF-006, RF-007, RF-008, RF-009, RF-010, RF-011, RNF-001, RNF-002, RNF-004, RNF-005, RNF-006.

## What Changes

- **Espaço.** Novo modelo: id, nome, uma conta fixa e um ou mais diretórios. O primeiro é a raiz principal. Cada espaço grava em `espacos/<id>/`: conversas, MCP, plugins, repositórios, skills ligadas, modelo, worktrees e o `--user-data-dir` do Code-OSS com as extensões. `accounts.json`, `browser/<id da conta>/`, as skills da máquina e `pessoal/` continuam compartilhados.
- **Escopo constante.** O runtime sobe com `--espaco <id>` e não troca de conta nem de diretórios enquanto está no ar. `SdkPort` deixa de guardar `_current`. A run abre com `cwd` na raiz principal e `dirs` nos outros diretórios (`LocalAgentOptions.dirs`, no `cursor-sdk` 1.5.3).
- **Um aplicativo por espaço.** Janela e runtime juntos, com lock por espaço. Abrir de novo traz a janela que está aberta. Fechar encerra só aquele runtime; com run em curso, ele segue sem janela até ela acabar.
- **Início e lançadores.** O atalho geral da área de trabalho deixa de abrir o editor e passa a abrir o Início, um modal com a lista de espaços, Abrir e Novo (nome, conta, diretórios). Criar espaço grava o espaço e, na mesma ação, o lançador dele na área de trabalho e no menu, que abre o editor direto com aquela conta e aqueles diretórios. O Início também tem Editar diretórios, Recriar atalho, Apagar espaço, Contas e a seção Celular. A janela mostra o nome e a cor do espaço na barra.
- **Scripts.** `scripts/abrir-janela` sem argumento garante o guia e abre o Início; com `--espaco <id>` abre aquele espaço; deixa de matar o processo da 8765. `scripts/instalar` grava e confere o lançador geral do Início e repara os lançadores dos espaços que já existem.
- **Sai da janela do espaço.** A aba Pastas, o seletor de pasta, a troca de pasta por `vscode.openFolder`, a troca de conta e a aba App. A aba de conta passa a ser Detalhes: conta do espaço, consumo do período e Trocar (renova a chave da mesma conta). Adicionar, Sair e Apagar conta vão para o Início.
- **Guia.** Processo sem janela, um por máquina, dono da porta 8765, do segredo do celular e do túnel. Lista os espaços como pastas e encaminha cada pedido ao runtime do espaço, que sobe sem janela se estiver fechado e desce ocioso. Credencial interna entre guia e espaço. O segredo do celular não chega ao espaço; a chave da plataforma não chega ao guia.
- **O celular não muda.** As nove rotas de `FoldersClient` continuam com os mesmos corpos e códigos.
- **Gravação contínua.** `conversations.json` de cada espaço é gravado a cada mudança, de forma atômica.
- **Migração.** Nenhum espaço nasce sozinho. Na primeira subida, os arquivos antigos vão para `migracao-<data>/` e o Início mostra os pares (conta, pasta) com conversas. A pessoa cria cada espaço com uma conta e um diretório, e as conversas daquele par entram nele; MCP, plugins e tokens da conta são copiados, e a janela antiga vai para o primeiro espaço. O que sobrar fica guardado até a pessoa descartar.
- **Celular.** O app lista as conversas de todos os espaços, agrupadas por espaço, e abre chat novo no espaço escolhido. A lista de modelos é a união dos espaços; a escolha do celular vale para chat novo, e o chat existente mantém o seu modelo.

## Capabilities

### New Capabilities

- `espacos`: o modelo de espaço, os dados isolados, o escopo constante, o Início, os lançadores por espaço e a migração.
- `guia`: o processo-guia, a escuta da casa, o encaminhamento ao espaço, o espaço fechado e a credencial interna.

### Modified Capabilities

- `aplicativo-unico`: um aplicativo por espaço.
- `processo`: o runtime do espaço e o guia sobem e encerram cada um por si.
- `pastas`: os diretórios passam a ser do espaço e o cadastro sai da janela.
- `chave`: contas da máquina no Início; Trocar renova a chave da mesma conta.
- `celular`: o segredo e a escuta da casa passam ao guia.
- `tunel`: um túnel por máquina, no guia, controlado no Início.
- `janela-do-editor`: a barra mostra o espaço; os dados vão para `espacos/<id>/`.
- `configuracoes-do-editor`: saem Pastas, App e a troca de conta; Detalhes é a aba de conta.
- `chat-do-editor`: cada conversa fica no espaço em que nasceu; gravação contínua.
- `atalho`: lançador geral e lançador por espaço.
- `run`: o celular abre a run no espaço, com várias raízes.
- `modelo`: lista unida dos espaços no guia, escolha do celular separada da do editor, chat novo com a escolha do celular e chat existente com o seu modelo.

## Impact

- Código: `__main__.py`, `application.py`, `window.py`, `shortcut.py`, `copy_store.py`, `folders.py`, `domain.py`, `runs.py`, `sdk_run.py`, `http.py`, `editor_settings.py`, `worktrees.py`, `commands.py`, `editor-extension/` e `scripts/abrir-janela`. Novos: `spaces.py`, `guide.py`, `migration.py`.
- Testes: pytest com SDK falso, sem rede e sem chave, inclusive o guia com runtimes falsos.
- Desenho: `docs/design/editor.html` perde a aba Pastas, a aba App e a troca de conta, e ganha a maquete do Início. Esse desenho vem antes do código da etapa 2.
- O Android em `../cloud-agent` não muda. O clone `../code-oss` não muda: o lock por `--user-data-dir` e o `.code-workspace` já funcionam (spike de 2026-12-16).
- Changes abertas: `skills-na-run` passa a ler «a conta do espaço» onde diz «a conta em uso». `claude-na-run` (#22) já foi revista para vir depois desta: provedor fixo no espaço, gasto Claude da conta e «Trazer de outro espaço». `comandos-do-editor` não é afetada.

## Non-goals

- Mudar o app Android, o formato das rotas do celular ou o número de máquinas que ele guarda.
- Mudar o fork `../code-oss`. Um `WM_CLASS` por espaço, para o dock separar as janelas, fica para depois.
- Várias contas num espaço, ou trocar a conta de um espaço que tem conta.
- Compartilhar conversas entre espaços, ou mover uma conversa de espaço.
- Mostrar no celular os diretórios de um espaço como pastas separadas.
- Sincronizar espaços entre máquinas.
- Remote Control.
