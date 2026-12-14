<!-- github-issue: Matheus-Azevedo/workspace-agent#22 -->

## Resumo

**Problema.** A run local só fala com o Cursor (`sdk_run.py` → `cursor-sdk`). Quem tem chave da API da Anthropic não usa o Claude no chat deste aplicativo. A extensão Claude Code no painel Extensões não é o caminho: abre outro painel, fora das conversas que o processo grava e o celular lista.

**Proposta.** Conta Claude na aba Conta, com a chave da API conferida antes de gravar. Com essa conta em uso, a run abre o `claude-agent-sdk` (`ClaudeSDKClient`) na pasta cadastrada, no mesmo chat, com direcionar, Parar, continuar e retomar. A chave vai só para o subprocesso do agente. Decisões em `design.md`: provedor por conta em `accounts.json`, uma conta em uso por vez, sem seletor novo no compositor, roteador na frente das duas portas, prompt `claude_code` do SDK. MCP e plugins continuam por conta e entram na run Claude; «Trazer da conta» copia de outra conta sem token; o catálogo de plugins segue o provedor; Skills troca o grupo Cursor pelo grupo Claude; as regras de `.cursor/rules` entram na run Claude sem escrever arquivo na pasta.

**Aceite.**

- Conta Claude adicionada, trocada e apagada sem a chave aparecer, e só gravada depois que a Anthropic aceita.
- Run Claude na pasta cadastrada, com o fio (texto, pensamento, ferramenta, plano, tarefas, pergunta), Parar e direcionar.
- Conversa Claude retomada depois de o processo subir de novo, pelo id da sessão.
- A chave Claude fora de `os.environ`, de `api.cursor.com`, de Logs, de `conversations.json` e do celular.
- Servidores MCP e plugins ligados da conta Claude na run Claude; «Trazer da conta» sem `secret`, `oauth` nem `Authorization`; catálogo `anthropics/claude-plugins-official` na conta Claude.
- Skills pelo provedor da conta e regras do Cursor (e `AGENTS.md` quando há `CLAUDE.md`) na run Claude, com interruptor.
- Plano que espera Construir; modo e modelo trocados no meio da conversa valendo na sessão Claude; só dois subprocessos vivos.
- Detalhes da conta Claude com o gasto estimado das runs deste workspace no mês e, com chave Admin opcional, o gasto da organização pela API de uso e custo; sem sessão, semanal, plano nem percentagem. A chave Admin fora da run, do celular e de Logs.
- Celular com `/modelos` na conta Claude sem mudar a forma da resposta; `/best-of-n` e o menu `/` pelo provedor; instalador que confere o `claude-agent-sdk`.
- Contas e conversas do Cursor como antes. Uma run por vez nos dois provedores. Faixa e `editor.html` sem mudança.
- Cada cenário WHEN/THEN com teste nomeado em `code-spec.md`, pytest com SDK falso e sem rede.

**Fora de escopo.** Extensão Claude Code (Open VSX ou Anthropic). Login do claude.ai, OAuth ou assinatura. Bedrock, Claude Platform on AWS, Vertex e Foundry (futuro). Tirar ou trocar o `cursor-sdk`. Comandos, subagentes e hooks de plugin. Fontes de plugin `npm`, `archive` e `command`. Escrever `CLAUDE.md` ou `.claude/rules` na pasta. Parâmetros do modelo, Context Usage e custo por run no chat. Sessão e semanal, que são limites da assinatura do claude.ai.

**Docs da Anthropic.** [Overview](https://code.claude.com/docs/en/agent-sdk/overview) · [Quickstart](https://code.claude.com/docs/en/agent-sdk/quickstart) · [Python](https://code.claude.com/docs/en/agent-sdk/python) · [Sessions](https://code.claude.com/docs/en/agent-sdk/sessions) · [MCP](https://code.claude.com/docs/en/agent-sdk/mcp) · [System prompt](https://code.claude.com/docs/en/agent-sdk/modifying-system-prompts) · [Memória e regras](https://code.claude.com/docs/en/memory) · [Marketplace](https://code.claude.com/docs/en/plugins/marketplace-reference) · [Custo no Agent SDK](https://code.claude.com/docs/en/agent-sdk/cost-tracking) · [API de uso e custo](https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api)

## 1. Decisão e spike

- [ ] 1.1 Passar o ADR-005 de proposto a aceite e alinhar `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md`: o runtime tem dois SDKs, o Cursor continua o padrão, o Claude entra pela conta.
- [ ] 1.2 Spike fora de `src/`, num venv à parte e com uma chave de teste que não entra no git: confirmar se `ClaudeAgentOptions.session_id` fixa o id, se `query()` durante `receive_response()` direciona a run, como `interrupt()` fecha a resposta e se traz custo, se `total_cost_usd` e `usage` são do turno ou da sessão, se `CLAUDE_CONFIG_DIR` guarda algo da chave, se servidor de comando precisa de `"type": "stdio"` se `allowed_tools` com `mcp__<servidor>__*` deixa passar ferramenta que escreve no modo Plan, se negar `ExitPlanMode` termina a run com o plano, se `set_permission_mode` e `set_model` entre dois `query` valem para o turno seguinte se `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` é respeitado e onde o wheel guarda o binário do Claude Code. Anotar o resultado em `alteracoes.md` e ajustar `design.md` se preciso.
- [ ] 1.3 Fixar `claude-agent-sdk` no `pyproject.toml`, na versão usada no spike, ao lado do `cursor-sdk`.
- [ ] 1.4 `scripts/instalar` confere também a versão do `claude-agent-sdk`: `check_pacote` falha quando ele falta ou está em outra versão, para o `pip install -e .` rodar também em máquina já instalada. Avisa quando o pacote não trouxe o binário do Claude Code, sem executá-lo. O rótulo do passo muda junto em `scripts/instalar` e em `installer.py` (D23). Testes em `tests/test_instalar.py`.

## 2. Contas

- [ ] 2.1 `accounts.json` com `provider` por conta, `active_account()` com id, provedor e chave, e a cópia da chave no topo só para conta Cursor. Cobre o requisito Provedor da conta, com os testes dos cenários Arquivo de hoje, Conta Claude em uso e Volta para o Cursor.
- [ ] 2.2 Conferir a chave Claude em `GET /v1/models` antes de gravar, com a lista de modelos na mesma resposta. Cobre os cenários Chave aceita, Chave recusada e Sem rede.
- [ ] 2.3 Adicionar, trocar e apagar conta Claude na aba Conta, com a escolha do provedor no formulário e `claude/<id>/` removido em Apagar. Cobre os cenários Trocar com chave ruim, Apagar conta Claude e Aba Conta (sem login do claude.ai e sem «Claude Code»).
- [ ] 2.4 Detalhes da conta Claude com o gasto das runs do mês, a linha da organização quando há chave Admin, a frase e o link do Console, sem Relogar (D10). Cobre o requisito Detalhes da conta Claude.
- [ ] 2.5 `claude_spend.py` com `add_spend` puro e `claude-spend.json` por conta e mês UTC; Apagar tira a conta, Sair deixa (D24). Cobre o requisito Gasto das runs deste workspace.
- [ ] 2.6 Chave Admin opcional: `confirm_admin_key` em `claude_keys.py`, Adicionar, Trocar e Retirar em Detalhes, `adminKey` em `secrets_in` e fora do `env` da run (D25). Cobre o requisito Chave Admin da conta Claude e o cenário Chave Admin fora da run.
- [ ] 2.7 `claude_cost.py` com `read_org_cost`, o relatório antigo como reserva e um `PeriodCache` de 15 minutos (D25). Cobre o requisito Gasto da organização.

## 3. Adaptador Claude

- [ ] 3.1 Funções puras de mensagem para linha do fio em `claude_run.py`. Cobre o requisito Mensagens no fio, com os testes Texto em pedaços, Ferramenta com resultado, Ferramenta com erro, Plano e tarefas e Fim com erro.
- [ ] 3.2 `ClaudePort` com `open`, `send`, `steer`, `pull`, `cancel`, `resume`, `live` e `close`, chave só em `env`, `CLAUDE_CONFIG_DIR` por conta, `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` e import só na run Claude. Cobre os requisitos Run Claude na pasta cadastrada, Chave só no subprocesso, Configuração isolada, Import só na run Claude, Direcionar, continuar e Parar e Retomar depois de subir de novo.
- [ ] 3.3 `AskUserQuestion` por `can_use_tool` na pergunta que já existe. Cobre os cenários Escolher uma opção e Pular.
- [ ] 3.4 Binário ausente e falha do subprocesso, sem `stderr` em Logs. Cobre os cenários Binário ausente e Subprocesso falha.
- [ ] 3.5 Prompt `claude_code` com `append`, servidores ligados da conta em `mcp_servers` junto com `workspace`, `allowed_tools` sem `AskUserQuestion` e o nome do servidor na linha do fio. Cobre os requisitos Prompt do Claude Code e Servidores MCP da conta na run Claude.
- [ ] 3.6 No modo Plan, negar `ExitPlanMode` e terminar com o cartão do plano; Construir chama `set_permission_mode("acceptEdits")` antes de «Construa o plano.» (D19). Cobre o requisito Plano espera Construir.
- [ ] 3.7 Aplicar modo e modelo da conversa antes de cada envio com `set_permission_mode` e `set_model` (D20). Cobre o requisito Modo e modelo seguem a conversa.
- [ ] 3.8 Manter conectados só o cliente da run em curso e o da conversa em foco, com `focus(agent_id)` vindo de `Runs` (D22). Cobre o requisito Clientes vivos.
- [ ] 3.9 O `ResultMessage` entrega custo e uso a `on_spend`, fora do fio, somando só a diferença se o spike mostrar valor acumulado (D24). Cobre o requisito Custo do fim da resposta.

## 4. MCP, plugins, skills e regras

- [ ] 4.1 Aba MCP e plugins pela conta Claude, com o nome `workspace` reservado. Cobre os cenários Lista da conta Claude e Nome reservado.
- [ ] 4.2 «Trazer da conta» na aba MCP e plugins: servidores à mão e plugins da outra conta, sem `secret`, `oauth` nem `Authorization`, desligados, sem repetir nome e sem tocar a origem. Cobre o requisito Trazer da conta.
- [ ] 4.3 Catálogo `anthropics/claude-plugins-official` na conta Claude, com as fontes caminho relativo, `github`, `url` e `git-subdir` por `git`, cópia em `plugins/claude/<nome>/` e recusa de `npm`, `archive` e `command`. Cobre o requisito Catálogo de plugins pelo provedor.
- [ ] 4.4 Grupos de skills pelo provedor, com o grupo Claude de `~/.claude/skills` lido pelo workspace. Cobre o requisito Skills pelo provedor.
- [ ] 4.5 `rules.py` puro para `.cursor/rules` e `.cursorrules`, `read_rule` no servidor `workspace`, o `append` do prompt com o `AGENTS.md` quando há `CLAUDE.md`, e o interruptor em `skills.json`. Cobre os requisitos Regras do Cursor na run Claude e Interruptor das regras do Cursor.
- [ ] 4.6 Menu `/` com `.claude/commands` da pasta e `~/.claude/commands` na conta Claude, expandidos pelo workspace (D21). Cobre o requisito Comandos da conta Claude.

## 5. Roteador e run

- [ ] 5.1 `ProviderPorts` em `ports.py`, que escolhe a porta pela conta ao abrir e retomar e pelo prefixo do id no resto. Cobre o requisito Adaptador pela conta.
- [ ] 5.2 `Runs` lê a chave da conta em uso pelo provedor, preenche `RunRequest.provider` e não roda o limite do Cursor para conta Claude. Cobre os cenários Claude com Cursor em curso, Conta Cursor segue no Cursor, Cursor não recebe a chave Claude e Sem aviso de limite.
- [ ] 5.3 Ligar `ProviderPorts`, `SdkPort` e `ClaudePort` em `__main__.py`, com pergunta, servidores, skills, regras e aviso de mudança nas duas portas, e `on_spend` gravando em `claude-spend.json` na porta Claude. Cobre o cenário Lista do celular.
- [ ] 5.4 `/best-of-n` com a lista de modelos do provedor da conta em uso. Cobre o requisito Best-of-n pelo provedor.

## 6. Chat

- [ ] 6.1 Lista de modelos pelo provedor da conta em uso, na janela e em `GET`/`POST /modelos` do celular com a mesma forma de resposta, a escolha Claude em `model.json`, na chave `claude`, e `_set_model` sem o limite do Cursor. Cobre os cenários Lista Claude, Escolha separada, Modelos no celular e Escolher modelo sem limite.
- [ ] 6.2 `chat.html` com o rótulo «Claude Agent» e Padrão no seletor, sem parâmetros, sem aviso de limite e sem Context Usage inventado para a conta Claude. Cobre os cenários Trocar para Claude e Conversa não muda de provedor.

## 7. Caderno

- [ ] 7.1 Quando a implementação for pedida, registrar em `docs/` o que esta change deixou no código, com `claude/<id>/` e o campo `provider` na tabela de arquivos da visão, o README com o binário do Claude Code que vem no wheel, e `plugins/claude/`, `cursorRules` e o grupo Claude de skills na visão.
