<!-- github-issue: Matheus-Azevedo/workspace-agent#22 -->

## Resumo

**Depende de `espacos` (#24).** Esta change se implementa depois que `espacos` estiver implementada e arquivada.

**Problema.** A run local só fala com o Cursor (`sdk_run.py` → `cursor-sdk`). Quem tem chave da API da Anthropic não usa o Claude no chat deste aplicativo. A extensão Claude Code no painel Extensões não é o caminho: abre outro painel, fora das conversas que o processo grava e o celular lista.

**Proposta.** Conta Claude em Contas, no Início, com a chave da API conferida antes de gravar, e espaço Claude criado com ela. O provedor fica fixo no espaço. Num espaço Claude, a run abre o `claude-agent-sdk` (`ClaudeSDKClient`) na raiz principal, com os outros diretórios em `add_dirs`, no mesmo chat, com direcionar, enfileirar, paralelo, Parar, continuar e retomar. A chave vai só para o subprocesso do agente. Decisões em `design.md`: provedor por conta em `accounts.json` e fixo em `espaco.json`, uma porta por espaço sem roteador, sem seletor novo no compositor, prompt `claude_code` do SDK. MCP e plugins do espaço entram na run Claude; «Trazer de outro espaço» copia servidores sem token e a pasta dos plugins; o catálogo de plugins segue o provedor; Skills troca o grupo Cursor pelo grupo Claude; as regras de `.cursor/rules` de cada diretório entram na run Claude sem escrever arquivo. O gasto Claude é da conta, somado de todos os espaços dela.

**Aceite.**

- Conta Claude adicionada em Contas e em Novo espaço, trocada em Detalhes e apagada em Contas sem a chave aparecer, e só gravada depois que a Anthropic aceita.
- Espaço Claude com o provedor gravado em `espaco.json`; Escolher conta só com contas do mesmo provedor.
- Run Claude nos diretórios do espaço, com o fio (texto, pensamento, ferramenta, plano, tarefas, pergunta), Parar, direcionar e paralelo.
- Conversa Claude retomada depois de o runtime subir de novo, pelo id da sessão e com o `cwd` gravado.
- A chave Claude fora de `os.environ`, de `api.cursor.com`, de Logs, de `conversations.json` e do celular.
- Servidores MCP e plugins ligados do espaço na run Claude; «Trazer de outro espaço» sem `secret`, `oauth` nem `Authorization`, com cópia da pasta do plugin; catálogo `anthropics/claude-plugins-official` no espaço Claude.
- Skills pelo provedor do espaço e regras do Cursor (e `AGENTS.md` quando há `CLAUDE.md`) na run Claude, com interruptor.
- Plano que espera Construir; modo e modelo trocados no meio da conversa valendo na sessão Claude; só os clientes das runs em curso e o da conversa em foco vivos.
- Detalhes do espaço Claude com o gasto estimado das runs da conta no mês, em todos os espaços dela, e, com chave Admin opcional, o gasto da organização pela API de uso e custo; sem sessão, semanal, plano nem percentagem. A chave Admin fora da run, do celular e de Logs.
- Menu `/` pelo provedor: espaço Cursor só com comandos e skills do Cursor; espaço Claude com os comandos e as skills do Claude, sem as skills internas do Cursor.
- Celular com os modelos Claude na lista unida de `/modelos`, sem mudar a forma da resposta, e a escolha do celular só no espaço que tem o modelo; `/best-of-n` e o menu `/` pelo provedor; instalador que confere o `claude-agent-sdk`.
- Espaços Cursor como na `espacos`. Faixa sem ícone novo.
- Cada cenário WHEN/THEN com teste nomeado em `code-spec.md`, pytest com SDK falso e sem rede.

**Fora de escopo.** Extensão Claude Code (Open VSX ou Anthropic). Login do claude.ai, OAuth ou assinatura. Bedrock, Claude Platform on AWS, Vertex e Foundry (futuro). Tirar ou trocar o `cursor-sdk`. Mudar o provedor de um espaço ou espaço com os dois provedores. Comandos, subagentes e hooks de plugin. Fontes de plugin `npm`, `archive` e `command`. Escrever `CLAUDE.md` ou `.claude/rules` na pasta. Parâmetros do modelo, Context Usage e custo por run no chat. Sessão e semanal, que são limites da assinatura do claude.ai.

**Docs da Anthropic.** [Overview](https://code.claude.com/docs/en/agent-sdk/overview) · [Quickstart](https://code.claude.com/docs/en/agent-sdk/quickstart) · [Python](https://code.claude.com/docs/en/agent-sdk/python) · [Sessions](https://code.claude.com/docs/en/agent-sdk/sessions) · [MCP](https://code.claude.com/docs/en/agent-sdk/mcp) · [System prompt](https://code.claude.com/docs/en/agent-sdk/modifying-system-prompts) · [Memória e regras](https://code.claude.com/docs/en/memory) · [Marketplace](https://code.claude.com/docs/en/plugins/marketplace-reference) · [Custo no Agent SDK](https://code.claude.com/docs/en/agent-sdk/cost-tracking) · [API de uso e custo](https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api)

## 1. Decisão e spike

- [ ] 1.1 Passar o ADR-005 de proposto a aceite e alinhar `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md`: o runtime tem dois SDKs, o Cursor continua o padrão, o Claude entra pela conta do espaço, e o provedor fica fixo no espaço (ADR-006).
- [x] 1.2 Spike sem chave (2026-12-16), num venv à parte fora do projeto, lendo o `claude-agent-sdk` 0.2.195 instalado: `add_dirs` e `session_id` existem; `type` do servidor de comando é opcional e não há `cwd` (o adaptador usa `env -C`); binário em `_bundled/claude` com `_bundled/claude.version`; `setting_sources` tem de ir explícito. Resultado em `alteracoes.md` e na D5, D14, D23 e nas Open Questions de `design.md`.
- [ ] 1.3 Fixar `claude-agent-sdk` no `pyproject.toml`, na versão usada no spike, ao lado do `cursor-sdk`.
- [ ] 1.4 `scripts/instalar`, a partir dos passos que a `espacos` deixou, confere também a versão do `claude-agent-sdk`: `check_pacote` falha quando ele falta ou está em outra versão, para o `pip install -e .` rodar também em máquina já instalada. Avisa quando o pacote não trouxe o binário do Claude Code, sem executá-lo. O rótulo do passo muda junto em `scripts/instalar` e em `installer.py` (D23). Testes em `tests/test_instalar.py`.
- [ ] 1.5 Spike com chave, no começo da implementação, num venv à parte e com uma chave de teste num arquivo fora do git que o spike só repassa ao processo: confirmar se o `--session-id` pedido é o id da sessão e se `resume` acha a sessão com os mesmos `cwd` e `add_dirs`, se `query()` durante `receive_response()` direciona a run, como `interrupt()` fecha a resposta e se traz custo, se `total_cost_usd` e `usage` são do turno ou da sessão, se `CLAUDE_CONFIG_DIR` guarda algo da chave, se `allowed_tools` com `mcp__<servidor>__*` deixa passar ferramenta que escreve no modo Plan, se negar `ExitPlanMode` termina a run com o plano, se `set_permission_mode` e `set_model` entre dois `query` valem para o turno seguinte, se `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` é respeitado, se o `CLAUDE.md` dos diretórios em `add_dirs` entra com `setting_sources=["project"]`, e se dois clientes com runs ao mesmo tempo no mesmo processo funcionam. Anotar em `alteracoes.md` e ajustar `design.md` se preciso.

## 2. Contas

- [ ] 2.1 `accounts.json` com `provider` por conta, `account_of()` com id, provedor e chave, a cópia da chave no topo só para conta Cursor, e `provider` gravado em `espaco.json` ao criar o espaço, com Escolher conta só do mesmo provedor. Cobre os requisitos Provedor da conta e Conta fixa do espaço, com os testes dos cenários Arquivo de hoje, Topo sem a chave Claude, Espaço Claude sem chave do Cursor, Espaço nasce com o provedor, Escolher conta do mesmo provedor e Espaço migrado.
- [ ] 2.2 Conferir a chave Claude em `GET /v1/models` antes de gravar, com a lista de modelos na mesma resposta. Cobre os cenários Chave aceita, Chave recusada e Sem rede.
- [ ] 2.3 Adicionar conta Claude em Contas e em Novo espaço, com a escolha do provedor no formulário e o rótulo do provedor em Contas; Trocar em Detalhes com conferência e confirmação da organização; Apagar em Contas deixando os espaços sem conta, com `espacos/<id>/claude/`. Atualizar `docs/design/inicio.html` com o provedor em Contas e em Adicionar conta. Cobre os cenários Conta Claude no Novo espaço, Trocar com chave ruim, Trocar pede confirmação, Apagar conta Claude e Adicionar conta Claude (sem login do claude.ai e sem «Claude Code»).
- [ ] 2.4 Detalhes do espaço Claude com o gasto das runs da conta no mês, a linha da organização quando há chave Admin, a frase e o link do Console, sem Relogar, Apagar nem Sair (D10), e a variante Claude de Detalhes em `docs/design/editor.html` (o desenho já está lá desde 2026-12-16; falta o código). Cobre os requisitos Conta e chave (cenário Detalhes no espaço Claude) e Detalhes da conta Claude.
- [ ] 2.5 `claude_spend.py` com `add_spend` puro e `claude-spend.json` na raiz da cópia, por conta e mês UTC, com `claude-spend.lock` em cada gravação; Apagar a conta tira a conta, Sair e Apagar espaço deixam (D24). Cobre o requisito Gasto das runs da conta.
- [ ] 2.6 Chave Admin opcional: `confirm_admin_key` em `claude_keys.py`, Adicionar, Trocar e Retirar em Detalhes, gravada com `accounts.lock`, `adminKey` em `secrets_in` e fora do `env` da run (D25). Cobre o requisito Chave Admin da conta Claude e o cenário Chave Admin fora da run.
- [ ] 2.7 `claude_cost.py` com `read_org_cost`, o relatório antigo como reserva e um `PeriodCache` de 15 minutos (D25). Cobre o requisito Gasto da organização.

## 3. Adaptador Claude

- [ ] 3.1 Funções puras de mensagem para linha do fio em `claude_run.py`. Cobre o requisito Mensagens no fio, com os testes Texto em pedaços, Ferramenta com resultado, Ferramenta com erro, Plano e tarefas e Fim com erro.
- [ ] 3.2 `ClaudePort` com `open`, `send`, `steer`, `pull`, `cancel`, `resume`, `live` e `close`, `cwd` na raiz principal e `add_dirs` com os outros diretórios, chave só em `env`, `CLAUDE_CONFIG_DIR` em `espacos/<id>/claude/`, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` e import só no espaço Claude. Cobre os requisitos Run Claude nos diretórios do espaço, Chave só no subprocesso, Configuração isolada, Import só no espaço Claude, Direcionar, continuar e Parar e Retomar depois de subir de novo.
- [ ] 3.3 `AskUserQuestion` por `can_use_tool` na pergunta que já existe. Cobre os cenários Escolher uma opção e Pular.
- [ ] 3.4 Binário ausente e falha do subprocesso, sem `stderr` em Logs. Cobre os cenários Binário ausente e Subprocesso falha.
- [ ] 3.5 Prompt `claude_code` com `append`, servidores ligados do espaço em `mcp_servers` junto com `workspace`, `allowed_tools` sem `AskUserQuestion` e o nome do servidor na linha do fio, e `env -C` no servidor de comando com `cwd`. Cobre os requisitos Prompt do Claude Code e Servidores MCP do espaço na run Claude.
- [ ] 3.6 No modo Plan, negar `ExitPlanMode` e terminar com o cartão do plano; Construir chama `set_permission_mode("acceptEdits")` antes de «Construa o plano.» (D19). Cobre o requisito Plano espera Construir.
- [ ] 3.7 Aplicar modo e modelo da conversa antes de cada envio com `set_permission_mode` e `set_model` (D20). Cobre o requisito Modo e modelo seguem a conversa.
- [ ] 3.8 Manter conectados só os clientes das runs em curso e o da conversa em foco, com `focus(agent_id)` vindo de `Runs` (D22). Cobre o requisito Clientes vivos.
- [ ] 3.9 O `ResultMessage` entrega custo e uso a `on_spend`, fora do fio, somando só a diferença se o spike mostrar valor acumulado (D24). Cobre o requisito Custo do fim da resposta.

## 4. MCP, plugins, skills e regras

- [ ] 4.1 Aba MCP e plugins no espaço Claude, com o nome `workspace` reservado. Cobre os cenários Lista do espaço Claude e Nome reservado.
- [ ] 4.2 «Trazer de outro espaço» na aba MCP e plugins: servidores à mão e plugins do outro espaço, sem `secret`, `oauth` nem `Authorization`, desligados, sem repetir nome e sem tocar a origem; pasta do plugin instalado copiada para `plugins/` deste espaço, plugin de Esta máquina no mesmo caminho (D16). Cobre o requisito Trazer de outro espaço.
- [ ] 4.3 Catálogo `anthropics/claude-plugins-official` no espaço Claude, com as fontes caminho relativo, `github`, `url` e `git-subdir` por `git`, cópia em `espacos/<id>/plugins/claude/<nome>/` e recusa de `npm`, `archive` e `command`. Cobre o requisito Catálogo de plugins pelo provedor.
- [ ] 4.4 Grupos de skills pelo provedor do espaço, com o grupo Claude de `~/.claude/skills` lido pelo workspace. Cobre o requisito Skills pelo provedor.
- [ ] 4.5 `rules.py` puro para `.cursor/rules` e `.cursorrules` de cada diretório do espaço, com o nome do diretório quando há mais de um, `read_rule` no servidor `workspace`, o `append` do prompt com o `AGENTS.md` quando há `CLAUDE.md`, e o interruptor no `skills.json` do espaço. Cobre os requisitos Regras do Cursor na run Claude e Interruptor das regras do Cursor.
- [ ] 4.6 Menu `/` pelo provedor do espaço (D21): `listed_commands`, `expand_command`, `_slash_items` e `Runs.list_commands` recebem o provedor; espaço Claude soma `.claude/commands` (diretórios, projetos filhos e máquina), o grupo Claude e `.claude/skills/` dos diretórios, e tira o grupo Cursor; espaço Cursor não lê nada de `.claude`. Cobre o requisito Menu / pelo provedor.

## 5. Porta e run

- [ ] 5.1 `__main__.py` monta a porta pelo `provider` de `espaco.json`: `SdkPort` ou `ClaudePort`, sem roteador; conversa com id de outro provedor responde agente salvo não encontrado. Cobre o requisito Adaptador pelo espaço.
- [ ] 5.2 `Runs` lê a chave da conta do espaço e não roda o limite do Cursor no espaço Claude; entrega `steer`, `queue` e `parallel` na porta Claude como na `run`. Cobre os requisitos Várias runs no espaço Claude e os cenários Cursor não recebe a chave Claude e Sem aviso de limite.
- [ ] 5.3 Ligar `ClaudePort` em `__main__.py`, com pergunta, servidores, skills, regras e aviso de mudança, e `on_spend` gravando em `claude-spend.json` com lock. Cobre o cenário Lista do celular.
- [ ] 5.4 `/best-of-n` com a lista de modelos do provedor do espaço. Cobre o requisito Best-of-n pelo provedor.

## 6. Chat

- [ ] 6.1 Lista de modelos pelo provedor do espaço, na janela, a lista Claude em `modelos.json` para a lista unida do celular com a mesma forma de resposta, a escolha Claude no `model.json` do espaço, na chave `claude`, e `_set_model` sem o limite do Cursor. Cobre os cenários Lista Claude, Escolha do Cursor copiada, Modelos no celular, Modelo Claude num espaço Cursor e Escolher modelo sem limite.
- [ ] 6.2 `chat.html` com o rótulo «Claude Agent» e Padrão no seletor, sem parâmetros, sem aviso de limite e sem Context Usage inventado no espaço Claude. Cobre os cenários Espaço Claude e Dois espaços nos mesmos diretórios.

## 7. Caderno

- [ ] 7.1 Quando a implementação for pedida, registrar em `docs/` o que esta change deixou no código: `provider` em `accounts.json` e em `espaco.json`, `espacos/<id>/claude/` e `claude-spend.json` na tabela de arquivos da visão, o README com o binário do Claude Code que vem no wheel, e `plugins/claude/`, `cursorRules` e o grupo Claude de skills na visão.
