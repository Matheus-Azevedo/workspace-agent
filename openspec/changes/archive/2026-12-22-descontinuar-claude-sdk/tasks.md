<!-- github-issue: Matheus-Azevedo/workspace-agent#34 -->

## 0. ADR e desenho

- [x] 0.1 Conferir que a fase 4 da `chat-completo` está commitada e reler os números de linha do inventário do `design.md`
- [x] 0.2 Fechar os itens «A decidir» do `design.md` e ajustar os deltas em `specs/` se algum mudar
- [x] 0.3 `docs/adr/ADR-008-descontinuar-provedor-claude.md`; ADR-005 ganha «Substituída pela ADR-008»; ADR-007 e `docs/README.md` apontam para ela
- [x] 0.4 `docs/design/inicio.html`: sem o método «Claude»; espaço e conta «descontinuado» com a orientação de criar um espaço `claude-extension`
- [x] 0.5 `docs/design/editor.html`: sem o provedor «Claude», sem `fichaClaude`, sem «Restore checkpoint» e sem as regras do Cursor na run Claude

## 1. Remover o checkpoint

- [x] 1.1 `runs.py`: sem a ação `restoreCheckpoint`, `_rewind`, `_restore_checkpoint`, `_bind_checkpoint`, `CHECKPOINT_*`; linhas antigas com `uuid` ou `checkpoint_restored` carregam e são ignoradas (`chat.py`, `runs.py`)
- [x] 1.2 `chat.py`: sem `data-checkpoint` e sem `CHECKPOINT_NOTE`
- [x] 1.3 `chat.html` e `extension.js`: sem o botão, a confirmação, o CSS e o prazo `restore`
- [x] 1.4 `claude_run.py`: sem `rewind`, `enable_file_checkpointing` e `replay-user-messages` (sai inteiro na fase 2; aqui só para a fase 1 fechar sozinha)
- [x] 1.5 Testes: apagar `tests/test_chat_completo_4_checkpoint.py`, tirar `rewind` de `fake_ports.py` e `checkpoint` de `fake_sdk.py`; novo: conversa com `uuid` e `checkpoint_restored` em disco abre sem erro, sem nota na tela e no celular

## 2. Remover o provedor do runtime

- [x] 2.1 `domain.py`: `RETIRED_PROVIDERS`, `provider_from` preserva `claude`, `PROVIDERS` sem ele (decisão 7), com teste de que conta legada nunca é lida como Cursor
- [x] 2.2 `__main__.py`: sem `ClaudePort`, leitor de modelos, gasto, `choice_key` e regras; `models.py` sem o parâmetro `key`
- [x] 2.3 `runs.py`: sem os ramos `claude` (Summarize, `edit`, Context Usage, limite do período, rótulos de modelo)
- [x] 2.4 Apagar `claude_run.py`, `claude_keys.py`, `claude_spend.py`, `claude_cost.py`, `rules.py` e os ganchos em `http.py` e `copy_store.py`
- [x] 2.5 `editor_settings.py`: sem Trocar Claude, chave Admin, Detalhes Claude, catálogo, skills de `~/.claude`, regras e nome reservado; consumo só para conta `cursor` (guarda positiva)
- [x] 2.6 `commands.py` e `plugins.py`: sem a leitura de `.claude/` e sem o catálogo do Claude
- [x] 2.7 `pyproject.toml` sem `claude-agent-sdk`; `scripts/instalar` sem a conferência do pacote e do binário; `README.md`

## 3. Espaço e conta `claude` legado

- [x] 3.1 Recusar criar conta `claude`, criar espaço com ela, Escolher conta `claude` e Trocar a chave dela (`lobby.py`, `spaces.py`, `editor_settings.py`)
- [x] 3.2 Início: documento com `discontinued` em espaço e conta; sem Abrir, Escolher conta, Editar diretórios, Recriar atalho; com Apagar espaço, Sair e Apagar conta (`lobby.py`)
- [x] 3.3 Runtime recusa subir o espaço descontinuado antes de gravar; o atalho antigo mostra a frase (`__main__.py`)
- [x] 3.4 Guia: fora de `/pastas`, `/conversas` e `/modelos`; 409 nas rotas dele, sem subir runtime (`guide.py`)
- [x] 3.5 Espaço descontinuado continua origem de «Trazer de outro espaço»

## 4. Front e desenho

- [x] 4.1 `chat.html`: sem `provedor === "claude"` e sem `sem-editar`
- [x] 4.2 `configuracoes.html`: sem `fichaClaude`, chave Admin, `.uso-claude` e regras do Cursor na run Claude
- [x] 4.3 `inicio.html`: sem o método «Claude»; estado «descontinuado» conforme o desenho da 0.4
- [x] 4.4 `extension.js`: restos do provedor (`modelsLabel`, se decidido na 0.2)

## 5. Testes

- [x] 5.1 Passar `_machine`, `_space`, `_up` e `_Setup` para quem continua usando, antes de apagar os arquivos
- [x] 5.2 Apagar `fake_claude.py`, `test_claude_run.py`, `test_claude_adaptador.py`, `test_porta_claude.py`, `test_gasto_claude.py`, `test_modelos_claude.py`; cortar `test_contas_claude.py`, `test_skills_claude.py`, `test_mcp_claude.py` e os testes do fake em `test_fake_sdk_chat_completo.py`
- [x] 5.3 Ajustar os testes mistos listados no `design.md`
- [x] 5.4 Novo: espaço legado não abre (Início, atalho, guia) e nenhum arquivo dele muda
- [x] 5.5 Novo: criar conta ou espaço `claude` é recusado; a chave legada não vai a pedido nenhum
- [x] 5.6 Novo: com `sys.modules["claude_agent_sdk"] = None`, o runtime Cursor, o runtime da extensão, o guia e o Início sobem e respondem
- [x] 5.7 Novo: extensão intacta (conta por `configDir`, ambiente da janela, sessões no celular, `.claude/` intocado)

## 6. Specs e docs

- [x] 6.1 Sincronizar as principais com os deltas; apagar `openspec/specs/claude-na-run/`
- [x] 6.2 `docs/CONVENCOES-APP.md`, `docs/01-visao-e-escopo.md`, `docs/03-arquitetura-e-stack.md`, `docs/design/README.md`
- [x] 6.3 Grep final: sobra de `claude` só na extensão, no legado e nos arquivos arquivados

## 7. Revisão e fechamento

- [x] 7.1 `/opsx-review`
- [x] 7.2 Aguardar `testar` (roda `pytest`)
- [x] 7.3 Aguardar `prosseguir` (commita e arquiva; a `chat-completo` arquiva antes)
