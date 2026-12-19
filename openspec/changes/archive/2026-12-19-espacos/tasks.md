<!-- github-issue: Matheus-Azevedo/workspace-agent#24 -->

## 0. Antes do código

- [x] 0.1 Spike: duas janelas do Code-OSS com `--user-data-dir` diferentes ao mesmo tempo, relançamento com o mesmo diretório e `.code-workspace` de duas raízes (2026-12-16, diretórios temporários, sem a extensão)
- [x] 0.2 Spike: `LocalAgentOptions(cwd=…, dirs=[…])` no `cursor-sdk` 1.5.3 instalado, sem chave e sem rede (2026-12-16)
- [x] 0.3 Desenho do Início em `docs/design/inicio.html`: lista, sem espaço, Novo espaço, adicionar conta, recusas, espaço criado com o lançador, editar diretórios, apagar espaço, contas, apagar conta, espaço sem conta, celular, porta ocupada, migração e a barra do espaço
- [x] 0.4 (2026-12-16) Atualizar `docs/design/editor.html`: tirar as abas Pastas e App e a troca de conta; a aba de conta passa a ser Detalhes com Trocar; a barra de título com o nome e a cor do espaço; a barra de estado com o nome do espaço; Área de trabalho com Recriar atalho deste espaço
- [x] 0.5 Confirmar com a pessoa as perguntas abertas do `design.md` (2026-12-16): o guia fica no ar sem janela; nenhum espaço automático na migração, a pessoa cria e os dados antigos entram; celular com as conversas de todos os espaços agrupadas, lista de modelos unida, escolha do celular para chat novo e chat existente com o seu modelo
- [x] 0.6 `/opsx-code-spec` sem `TBD` que bloqueie

## 1. Etapa 1 — espaço, dados isolados e escopo constante

- [x] 1.1 `domain.py`: `Space` e a validação (nome, conta, diretórios, raiz principal), sem disco e sem socket
- [x] 1.2 `spaces.py`: ler e gravar `espacos/<id>/espaco.json`, gerar o id, listar os espaços, `.code-workspace` do espaço
- [x] 1.3 `copy_store.py`: raiz do espaço separada da raiz da máquina; `accounts.lock` em toda gravação de `accounts.json`
- [x] 1.4 `EditorSettings`: duas raízes; MCP, plugins, repositórios, skills ligadas, worktrees e `editor/` na do espaço; contas, `browser/` e `pessoal/` na da máquina; `_mine` sem a conta ativa
- [x] 1.5 `__main__.start`: `--espaco <id>`; `Runs` recebe um `Scope` imutável; sai `read_account` e a leitura de `catalog.chosen`; sem `--espaco`, lê os dados antigos como espaço implícito até a etapa 4
- [x] 1.6 `sdk_run.py`: tirar `_current`; `RunRequest` com `dirs`; `LocalAgentOptions(cwd=…, dirs=…)` em `_open` e `_resume`
- [x] 1.7 `runs.py`: conversa grava `cwd` e `dirs`; retoma no `cwd` gravado; `_checkout` por caminho de repositório
- [x] 1.8 `worktrees.py`, `commands.py` e `_context_bits`: várias raízes
- [x] 1.9 Lock do espaço (`espaco.lock`) e `runtime.json` `0600`; segundo runtime do mesmo espaço sai sem gravar
- [x] 1.10 Gravação contínua de `conversations.json` (no máximo uma vez por segundo, fim de run, fechar), troca atômica com `fsync`
- [x] 1.11 Escuta local com credencial interna em toda rota, salvo `/mcp/retorno`; a extensão manda a credencial
- [x] 1.12 Fechar encerra só o runtime do espaço; com run em curso, segue sem janela até ela acabar
- [x] 1.13 Teste: modelo de espaço (aceito, nome repetido, sem diretório, domínio sem disco)
- [x] 1.14 Teste: dados do espaço (servidor de um espaço, conta compartilhada, skill de plugin, skill da máquina)
- [x] 1.15 Teste: escopo constante (outra conta ativa no arquivo, duas conversas em paralelo) e várias raízes (dois diretórios, ordem trocada, comandos das duas raízes), com SDK falso
- [x] 1.16 Teste: um processo por espaço, fechar encerra só o espaço, fechar com run em curso
- [x] 1.17 Teste: gravação contínua (queda do processo, conversa sem segredo) e credencial interna (pedido local sem credencial, retorno do login MCP)
- [x] 1.18 Teste: `accounts.lock` com duas gravações juntas

## 2. Etapa 2 — Início, lançadores e janela por espaço

- [x] 2.1 `window.py`: `--user-data-dir` e `--extensions-dir` em `espacos/<id>/editor`; abrir o `.code-workspace`; ambiente com espaço, escuta e credencial
- [x] 2.2 `ensure_editor_dir`: cor do espaço em `titleBar.activeBackground` dentro do escopo de cada tema, preservada por `_scoped_colors`; `window.title` com o nome do espaço
- [x] 2.3 Extensão: modo Início (sem espaço no ambiente) com o webview do `inicio.html`; modo espaço sem aba Pastas, sem aba App, sem troca de conta, sem `vscode.openFolder`; nome do espaço na barra de estado; `startRuntime` pelo espaço e pelo lock
- [x] 2.4 Detalhes como aba de conta, com Trocar que confere a mesma conta em `GET /v1/me`
- [x] 2.5 Início: lista, Abrir/Trazer, Novo espaço com Adicionar conta e seletor de diretório, recusas, Editar diretórios, Renomear e cor, Recriar atalho, Apagar espaço, Contas (Adicionar com conferência, Sair, Apagar com os espaços afetados), espaço sem conta com Escolher conta
- [x] 2.6 `shortcut.py`: lançador geral do Início e lançador por espaço; Criar espaço grava o espaço e o lançador na mesma ação; renomear regrava; apagar remove das duas pastas; `untrusted` não desfaz o espaço
- [x] 2.7 `scripts/abrir-janela`: sem argumento abre o Início; `--espaco <id>` abre o espaço; id inexistente abre o Início com aviso; deixa de matar a 8765, salvo o runtime antigo uma vez; log por destino com a redação da credencial interna
- [x] 2.8 `scripts/instalar` e `installer.py`: passo `atalho` com o mesmo id e o rótulo do Início; `--verificar` confere o geral e os dos espaços; repara os que apontam para outro caminho; não cria lançador de espaço; `DONE` e a mensagem final falam do Início
- [x] 2.9 (2026-12-19, verificada pela pessoa) Verificação manual com chave: run num espaço com dois diretórios escreve no segundo; duas runs em dois espaços que dividem um diretório
- [x] 2.10 Teste: Início (lançador geral, Criar espaço com o lançador, lançador do espaço, apagar espaço), janela identifica o espaço (duas janelas, troca de tema), pasta não se troca na janela
- [x] 2.11 Teste: conta fixa do espaço, Trocar com a mesma conta, chave de outra conta, nova recusada, contas no Início, apagar conta com espaços
- [x] 2.12 Teste: atalho (geral, do espaço, script ausente, espaço apagado) e scripts (abrir sem argumento, abrir um espaço com outro aberto, instalar com espaços, mesma lista de passos)
- [x] 2.13 Teste: configurações (Detalhes, sem aba App, Repositórios e MCP por espaço, perfil do navegador por conta, arquivos que cada aba grava)

## 3. Etapa 3 — guia, porta 8765, túnel e encaminhamento

- [x] 3.1 `guide.py`: `python -m workspace_agent.guia`, `guia.lock`, `guia.json`, `guia-credencial.json` `0600`; porta ocupada vira aviso
- [x] 3.2 Escuta da casa no guia: segredo, 401, 204 em rota desconhecida, log sem segredo nem credencial
- [x] 3.3 `GET /pastas` e `GET /conversas` do disco; `folder` = nome do espaço; conversas agrupadas por espaço, na ordem de `GET /pastas`
- [x] 3.4 Encaminhar por nome (`POST /runs`, `GET /comandos`) e por agente (`/runs/{a}/…`), com o índice agente → espaço e releitura antes do 404
- [x] 3.5 Espaço fechado: subir sem janela, esperar até 10 s, 502 se falhar; descer ocioso em 10 minutos sem run em curso; abrir a janela no runtime que já está no ar
- [x] 3.6 Modelos do celular (D11): cada runtime guarda `modelos.json`; `GET /modelos` com a lista unida no guia; `POST /modelos` grava a escolha do celular em `guia.json`; chat novo usa essa escolha se o espaço tem o modelo, senão a do espaço; chat existente usa o modelo gravado na conversa
- [x] 3.7 Túnel no guia; seção Celular do Início (Cabo e Wi-Fi, segredo, Gerar outro, túnel, cloudflared, Subir com a sessão, Encerrar o guia, Instalar este computador)
- [x] 3.8 O runtime do espaço deixa de abrir a 8765 e o túnel; sobe o guia se não o achar
- [x] 3.9 Teste: um guia por máquina, porta ocupada, guia continua sem janela, encerrar o guia
- [x] 3.10 Teste: espaços como pastas, conversas de todos os espaços (agrupadas por espaço, chat novo pelo celular no histórico), encaminhar ao espaço (run, continuação, espaço desconhecido), contrato idêntico (mesmo corpo, rota desconhecida), chave fora do guia
- [x] 3.11 Teste: espaço fechado (prompt, ocioso, run longa), credencial interna no encaminhamento, modelo do celular (sem conta, lista unida, escolha separada do editor, escolha na run, modelo que o espaço não tem, chat existente mantém o modelo)
- [x] 3.12 Teste: celular (segredo do guia, endereço da casa, gerar outro, pedido sem segredo) e túnel (endereço publicado, fechar um espaço com o túnel ligado, dois espaços pelo túnel)

## 4. Etapa 4 — dados antigos adotados pelos espaços

- [x] 4.1 `migration.py`: na primeira subida do guia sem `espacos/`, mover os arquivos antigos para `migracao-<data>/` e gravar `indice.json` com os pares (conta, pasta) e as contas com MCP, plugins e tokens; função pura para o índice, sem gravar
- [x] 4.2 Início: «Dados da versão anterior» com cada par, o número de conversas e Criar espaço, que abre Novo espaço com a conta e o diretório escolhidos; «Trazer servidores, plugins e tokens antigos desta conta» em Novo espaço; «Descartar dados antigos» com confirmação e a lista do que sobrou; atualizar a variante de migração em `docs/design/inicio.html`
- [x] 4.3 Adoção ao criar um espaço: conversas do par, conversa sem conta pelo diretório, cópia de MCP, plugins e tokens da conta e dos sem conta, `editor/` para o primeiro espaço e cópia de configurações e extensões para os seguintes, `model.json` e `skills.json` copiados, worktrees pelo diretório; o par sai do índice
- [x] 4.4 Idempotência: com `espacos/` existente, não move de novo; tirar o espaço implícito da etapa 1
- [x] 4.5 Teste: migração (Início vazio com dados antigos, espaço adota o par, segundo espaço com a mesma conta, descartar dados antigos, segunda subida)
- [x] 4.6 (2026-12-19, verificada pela pessoa) Verificação manual com os dados desta máquina, depois de uma cópia de `~/.local/share/workspace-agent`

## 5. Documentação e fecho

- [x] 5.1 Atualizar `docs/01-visao-e-escopo.md`, `docs/03-arquitetura-e-stack.md`, `docs/CONVENCOES-APP.md`, `docs/design/README.md` e `README.md` para o que o código passou a fazer
- [x] 5.2 (2026-12-16) Avisar `skills-na-run`: revista; a parte das skills saiu (feita pela `revisao-e-melhorias`) e ficou só a pergunta no celular, depois da `espacos`, com as rotas `GET`/`POST /runs/{agentId}/pergunta` encaminhadas pelo guia. A `claude-na-run` já foi revista em 2026-12-16: provedor fixo no espaço (`provider` em `espaco.json`), gasto Claude da conta e «Trazer de outro espaço»
- [ ] 5.3 `/opsx-review`
