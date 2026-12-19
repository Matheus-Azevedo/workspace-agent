# Alterações durante a construção

A change foi proposta em 2026-12-13, sem código.

O spike da task 1.2 anota aqui o que confirmou sobre `session_id`, direcionar com `query()`, `interrupt()` e `CLAUDE_CONFIG_DIR`, e o que mudou em `design.md` por causa disso.

## 2026-12-14 — Revisão da proposta, antes do código

- MCP e plugins saem do fora de escopo. Servidores e plugins já eram por conta em `mcp.json`, o OAuth é do próprio workspace e `run_config` já devolve o formato de `mcp_servers` do SDK. A run Claude recebe os ligados da conta Claude, com `allowed_tools`, porque `acceptEdits` não aprova ferramenta MCP (D14).
- Entram «Trazer da conta» (D16), o catálogo de plugins pelo provedor com `anthropics/claude-plugins-official` (D17), as skills pelo provedor (D15) e a ponte das regras do Cursor sem escrever na pasta (D18), a pedido.
- A run Claude passa a abrir com o preset `claude_code`: sem `system_prompt`, o SDK usa um prompt mínimo, sem as instruções de segurança do Claude Code (D5).
- Do plugin entram só servidores e skills; comandos, subagentes, hooks e a opção `plugins` do SDK ficam fora, para tudo passar pelos interruptores da aba.
- Tasks renumeradas: o grupo 4 novo é MCP, plugins, skills e regras; roteador e run passa a 5, chat a 6, caderno a 7.

## 2026-12-14 — Última checagem contra o código de hoje

- Plano: no modo Plan o Claude pede `ExitPlanMode`, e aprovar faria ele editar sem Construir. A porta nega no Plan e Construir passa a `acceptEdits` (D19).
- Modo e modelo trocados no meio da conversa: o cliente Claude nasce com opções fixas; a porta aplica `set_permission_mode` e `set_model` antes de cada envio (D20). `_set_model` também deixa de rodar o limite do Cursor na conta Claude.
- Celular: `GET`/`POST /modelos` usavam a chave do topo e dariam 409 com conta Claude; passam a seguir a conta em uso, com a mesma forma de resposta, para o app `../cloud-agent` não mudar (D9).
- `/best-of-n` usava a lista guardada do Cursor; passa à lista do provedor (D9).
- `scripts/instalar` só conferia o `cursor-sdk`; passa a conferir o `claude-agent-sdk` e o binário (D23).
- Menu `/` ganha `.claude/commands` na conta Claude (D21). `AGENTS.md` entra na ponte quando a pasta também tem `CLAUDE.md` (D18). Só dois subprocessos vivos (D22). Relogar some na conta Claude (D12). `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` no `env` (D5).
- Conferido sem mudança: Logs e `conversations.json` já escondem a chave Claude (`secrets_in` junta todas as contas); voz usa o Google; Repositórios não entram na run; worktree já usa o `cwd` do checkout; a pergunta usa o mesmo `Questions` que `skills-na-run` levará ao celular.

## 2026-12-14 — Instalador em máquina já instalada

- `scripts/instalar` só roda `pip install -e .` quando `check_pacote` falha, e hoje ele confere só o `cursor-sdk`. Numa máquina já instalada, o `claude-agent-sdk` não entraria. D23 e a task 1.4 passam a dizer que `check_pacote` falha sem o `claude-agent-sdk` na versão do `pyproject.toml`, com o teste `test_instalar_atualiza_maquina_ja_instalada`.
- O rótulo do passo `pacote` também está em `STEPS` de `installer.py`, e `test_15_3_script_and_runtime_list_the_same_steps` exige os dois iguais. `installer.py` entra nos arquivos impactados.
- O spike (task 1.2) confirma onde o wheel guarda o binário do Claude Code, para o aviso do instalador.

## 2026-12-14 — Gasto na conta Claude

- Detalhes da conta Claude deixa de ter só a frase do Console. Mostra o gasto estimado das runs deste workspace no mês, somado do `ResultMessage` em `claude-spend.json` (D24), e, com uma chave Admin opcional, o gasto da organização pela API de uso e custo da Anthropic (D25). O link do Console fica para créditos, teto mensal e limites (D10).
- Sessão e semanal não entram: são limites da assinatura do claude.ai, que esta change não usa, e não existem para chave de API.
- A chave da run não lê o gasto da organização; os relatórios pedem chave Admin. Ela fica opcional, conferida antes de gravar, em `accounts.json` (`adminKey`), escondida em Logs por `secrets_in` e fora do `env` da run.
- Tasks novas: 2.5, 2.6, 2.7 e 3.9 (33 no total). O spike ganhou duas perguntas: se `total_cost_usd` é do turno ou da sessão, e se o Parar traz custo.
- Non-goals: «custo por run na tela» passa a «custo por run no chat»; sessão e semanal entram como fora de escopo.

## 2026-12-16 — Menu `/` pelo provedor

- A D21 só acrescentava `.claude/commands` na conta Claude. O menu junta três fontes (worktree, comandos e skills), a expansão usa a mesma lista de comandos e o celular tem uma rota de comandos. A D21 passa a dizer o que cada provedor lista nas três fontes, e o requisito vira «Menu / pelo provedor».
- Conta Cursor: só comandos e skills do Cursor; nada de `.claude`. Conta Claude: comandos de `.claude` (pasta, projetos filhos e máquina), grupo Claude e `.claude/skills/` da pasta, sem as skills internas do Cursor; os `.cursor/commands` do projeto continuam, porque a run recebe o texto já expandido.
- `expand_command`, `_slash_items` e `Runs.list_commands` recebem o provedor. Seis testes novos na task 4.6.

## 2026-12-16 — Revisão sobre `espacos` (#24)

A `espacos` será implementada antes desta change. Tudo o que dependia de «a conta em uso», da troca de conta na janela e de dados por conta na raiz passa a depender do espaço.

- **Provedor fixo no espaço** (D3, D4), escolhido pela pessoa entre três alternativas. `espaco.json` grava `provider` ao nascer, Escolher conta lista só contas do mesmo provedor, e o runtime monta uma porta só. Saem `ProviderPorts`, `ports.py` e `RunRequest.provider`. Entra o delta `chave` (MODIFIED «Conta fixa do espaço»). Recusadas: provedor que segue a conta, com histórico só para leitura; e oferta de espaço novo em Escolher conta.
- **Gasto da conta** (D24), decidido pela pessoa: dois espaços da mesma conta Claude somam no mesmo valor. `claude-spend.json` fica na raiz da cópia, ao lado de `accounts.json`, com `claude-spend.lock`, porque vários runtimes gravam nele. Detalhes diz «Gasto das runs desta conta em <mês>».
- **«Trazer de outro espaço»** (D16), escolhido pela pessoa entre quatro alternativas. O nome muda de «Trazer da conta». A pasta do plugin instalado é copiada para `plugins/` do espaço de destino; o plugin de Esta máquina mantém o caminho. Recusadas: plugins da máquina compartilhados, reinstalar da origem, e plugins fora do Trazer.
- **Contas no Início.** Adicionar conta Claude fica em Contas e em Novo espaço, com a escolha do provedor. Trocar fica em Detalhes, com confirmação da organização, porque a Anthropic não devolve e-mail nem organização. Apagar fica em Contas e deixa os espaços sem conta. Entra o MODIFIED «Conta e chave» em `configuracoes-do-editor`, para o Detalhes do espaço Claude não mostrar o consumo do Cursor.
- **Dados do espaço.** `CLAUDE_CONFIG_DIR` muda de `claude/<id da conta>/` para `espacos/<id>/claude/`, que sai com Apagar espaço. Também passam ao espaço `mcp.json`, `plugins/claude/`, `skills.json` (`cursorRules`) e `model.json` (chave `claude`). A chave `claude` continua porque a migração da `espacos` copia o `model.json` antigo, com a escolha do Cursor, para todos os espaços.
- **Várias raízes.** A run usa `cwd` na raiz principal e `add_dirs` com os outros diretórios. As regras do Cursor vêm de cada diretório, com o nome do diretório no nome da regra. O spike 1.2 ganha três perguntas: `add_dirs` e `resume`, `CLAUDE.md` dos diretórios extras, e dois clientes ao mesmo tempo.
- **Celular.** `/modelos` segue a D11 da `espacos` (ver a entrada seguinte).
- **Divergência com a spec `run` arquivada** (`e41a3a4`, entrega direcionar, enfileirar e paralelo). A change ainda dizia «uma run por vez nos dois provedores», com 409. O requisito passa a «Várias runs no espaço Claude», e a D22 mantém vivos os clientes de todas as runs em curso. O non-goal «duas runs, uma de cada provedor» sai.
- **Design.** Mudam `inicio.html` (provedor em Contas e em Adicionar conta) e a variante Claude de Detalhes em `editor.html`, nas tasks 2.3 e 2.4. O non-goal «sem mudança em `editor.html`» foi ajustado.
- **Tasks.** Continuam 33, com o mesmo número. Foram reescritas as tasks 1.1, 1.2, 1.4, 2.1, 2.3–2.6, 3.2, 3.5, 3.8, 4.1–4.6, 5.1–5.4, 6.1, 6.2 e 7.1. O grupo 5 passa a «Porta e run».
- **Testes.** Os testes de troca de conta deram lugar aos de espaço. Entraram também os testes de dois espaços da mesma conta, de origem apagada no Trazer, de run paralela e de regras de dois diretórios.

## 2026-12-16 — Modelos do celular pela regra da `espacos`

A `espacos` trocou o «espaço do celular» por uma regra que vale para qualquer espaço: lista unida dos modelos dos espaços, escolha do celular para chat novo quando o espaço tem o modelo, chat existente com o seu modelo (D11 da `espacos`, decidida com a pessoa).

- D9: o runtime Claude guarda a lista Claude em `modelos.json`, e a lista unida do celular passa a ter modelos do Cursor e do Claude. Um modelo Claude escolhido no celular não vale num espaço Cursor, e o contrário também; o chat novo usa a escolha do espaço.
- Requisito «Celular na mesma API» com o cenário novo «Modelo Claude num espaço Cursor». Task 6.1 e os testes da 6.1 mudam junto.

## 2026-12-16 — Spike sem chave (task 1.2)

Num venv à parte, fora do projeto, com o `claude-agent-sdk` 0.2.195 (Claude Code 2.1.348, Linux x86_64) instalado do PyPI. Só leitura do pacote: sem chave, sem rede para a Anthropic e sem executar o binário.

- `add_dirs` existe e vira um `--add-dir` por diretório; `session_id` vira `--session-id`; `resume` vira `--resume`.
- O servidor de comando aceita ficar sem `"type": "stdio"`, mas o tipo não tem `cwd`. O adaptador passa `env -C <cwd>` antes do comando quando há `cwd` (D14, Riscos).
- O binário fica em `claude_agent_sdk/_bundled/claude`, cerca de 300 MB, com `_bundled/claude.version`. É isso que o instalador confere (D23).
- `setting_sources` ausente lê `user` e `project`; a porta passa `["project"]` sempre.
- `env` vence o ambiente herdado nas chaves que define.
- Existem `interrupt`, `set_permission_mode` e `set_model` no cliente, e `total_cost_usd`, `usage` e `session_id` no `ResultMessage`.
- Entram com o pacote `anyio`, `jsonschema`, `mcp` (com `starlette`, `uvicorn` e `pydantic`) e `sniffio`.
- O que precisa de chamada real ficou na task nova 1.5, para o começo da implementação. São 34 tasks.

## 2026-12-19 — Etapa E1 (tasks 1.1, 1.3, 1.4) e reconciliação com a `espacos`

- 1.1: ADR-005 passou a «aceito»; `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md` dizem que o runtime tem dois SDKs, com o Cursor como padrão, o Claude pela conta e o provedor fixo no espaço (ADR-006).
- 1.3: `pyproject.toml` fixa `claude-agent-sdk==0.2.195`, a versão do spike 1.2, ao lado do `cursor-sdk==1.5.3`.
- 1.4: `check_pacote` falha sem o `claude-agent-sdk` ou em outra versão; avisa, na nota do passo, quando falta `_bundled/claude`, só olhando se o arquivo existe. Rótulo igual em `scripts/instalar` e `installer.py`: «workspace-agent, cursor-sdk e claude-agent-sdk no .venv». Testes: `test_instalar_confere_claude_agent_sdk` e `test_instalar_atualiza_maquina_ja_instalada`.
- Reconciliação do `code-spec.md` com a `espacos` já mesclada: `Scope` e `Space` ficam em `domain.py` (e `Space` ainda não tem `provider`); a «página do Início» é `lobby.py` mais `editor-extension/inicio.html`; `EditorSettings` recusa as ações de conta em `_SCOPE_ACTIONS` (a conta entra por `Lobby._add_account`); apagar conta é `forget_account`; `RunRequest.dirs` já existe e serve ao `add_dirs`; `modelos.json` é `MODEL_LIST` em `models.py`. Detalhes na seção «Reconciliação com a `espacos`» do `code-spec.md`.

## 2026-12-19 — E2b, API de uso e custo lida na doc

- A doc (`usage-cost-analytics-api`) confirma `GET /v1/organizations/analytics/cost`, cabeçalhos `anthropic-version` e `anthropic-beta: analytics-usage-cost-2026-08-24`, `amount` em centavos como texto com seis casas, `data_refreshed_at` nulo com `data` vazio. Sem `group_by`, a soma do mês vem em uma linha; o código soma as linhas que vierem.
- A doc não traz o formato do erro «relatório indisponível para a organização». Decisão: 404 (ou 400 com «not available», «unavailable» ou «not supported» no corpo) cai para `GET /v1/organizations/cost_report` (`bucket_width=1d`, `limit=31`, soma de `results[].amount`, «Atualizado até» no último `ending_at`). Conferir com uma chave Admin real quando houver.
- «Atualizado até» sai em UTC, com o sufixo «UTC», para não depender do fuso da máquina.
- `confirm_admin_key` devolve o primeiro valor; `PeriodCache.seed` o guarda e a primeira abertura de Detalhes não faz segundo pedido.

## 2026-12-19 — E3a, núcleo do adaptador (tasks 3.1 a 3.4)

- `claude_run.py` nasceu sem o spike 1.5: cada comportamento que ele deve confirmar está num ponto só do código, com o comentário `# SPIKE-1.5:`, e a porta escolhe o caminho seguro enquanto não houver confirmação.
- Logs: `Runs` não escreve no `Journal`; a porta ganhou `port.log(texto)`, que `__main__` liga ao `Journal` na task 5.3. Só recebe frases fixas («O Claude Agent não foi encontrado nesta máquina.», «O Claude Agent parou com erro.»), porque o texto de `ProcessError` traz o `stderr`.
- `parse_items` aceita `multiSelect` (o campo do `AskUserQuestion`) além de `allow_multiple` e `multiple`.

### Premissas não verificadas (spike 1.5)

Conferir com uma chave de teste antes de confiar; cada linha aponta o ponto do código (`# SPIKE-1.5:` em `claude_run.py`).

- `session_id` pedido na abertura é o id que a sessão usa (`_open`). Se não for, o `resume` do `claude-<uuid>` não acha a sessão.
- `resume` acha a sessão com os mesmos `cwd` e `add_dirs` da abertura (`_resume`).
- Sessão inexistente no `resume` aparece como erro com «No conversation found» no `connect()` ou no `query()` (`_session_missing`). Se vier só na leitura da resposta, a run termina em `error` em vez de 404.
- `query()` durante `receive_response()` direciona a run em curso (`_steer`). A porta conta os turnos pedidos e relê `receive_response()` até cada turno ter o seu `ResultMessage`; se o SDK recusar, `steer` devolve falso (422).
- `interrupt()` fecha a resposta (`_cancel`, `_read`, `DRAIN_SECONDS`): depois do Parar a leitura só esvazia a resposta, sem pôr nada no fio, e o próximo envio espera esse esvaziamento por até 5 s. Se o iterador nunca fechar, o próximo envio cancela a leitura.
- Fim da resposta sem `ResultMessage` e sem Parar vira `error` (`_read`).
- `total_cost_usd` e `usage` do `ResultMessage` são do turno ou da sessão (`spend_since` em `claude_run.py`): enquanto não se sabe, a porta assume acumulado e soma só a diferença; valor menor que o anterior entra inteiro. Se forem do turno, o gasto sai menor que o real (turno mais caro depois de um mais barato).
- Cliente retomado (`resume`) recomeça o total do zero: a porta não traz o total antigo da sessão (`_Session.spent`). Se o Claude Code devolver o total desde o início da sessão, a primeira resposta depois do `resume` soma o histórico inteiro de novo.
- `allowed_tools` com `mcp__<servidor>__*` libera as ferramentas MCP no `acceptEdits` e no Plan, e o curinga `*` vale no nome do servidor (`_options`). `AskUserQuestion` fora da lista passa por `can_use_tool`.
- O SDK escreve o nome do servidor trocando o que não é letra, número, `_` ou `-` por `_` (`server_key`); a spec cita `.` e espaço.
- Servidor de comando com `cwd` vira `env -C <cwd> <comando> <args>` (`claude_server_config`); o `env` do coreutils da máquina aceita `-C` (Linux, coreutils 8.28 ou mais).
- Negar `ExitPlanMode` com `interrupt=False` no Plan termina a resposta com o plano mostrado, sem editar nada e sem o Claude tentar outra saída (`_permission`).
- `set_permission_mode` e `set_model` entre turnos valem para o turno seguinte (`_apply`). O direcionamento (`steer`) não os aplica.
- Dois ou mais clientes ao mesmo tempo no mesmo processo, cada um com o seu subprocesso, sem se atrapalhar (`focus`, `_refocus`, `_read`).
- `create_sdk_mcp_server` e `tool` aceitam um JSON Schema como `input_schema` e o `workspace` aparece em `mcp_servers` como `{"type": "sdk", ...}` ao lado dos servidores externos (`_workspace_server`).
- Ainda não verificadas e fora desta etapa: `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC` respeitado e `CLAUDE.md` dos `add_dirs`.

## 2026-12-19 — Etapa E3b, adaptador completo (tasks 3.5 a 3.9)

- 3.5: sessão abre com o preset `claude_code` (e `append` quando há texto), `mcp_servers` com `workspace` (`read_skill`) mais os ligados do espaço, `allowed_tools` sem `AskUserQuestion`, e `env -C` no servidor de comando com `cwd`. A linha do fio mostra a ferramenta e o servidor como na aba.
- 3.6: no Plan, `ExitPlanMode` é negado sem `interrupt`; o cartão do plano passa a mostrar o texto do `ExitPlanMode` (antes só o de `createPlan` do Cursor). Construir chama `set_permission_mode("acceptEdits")` antes de «Construa o plano.».
- 3.7: `send(agent_id, prompt, mode, model)` só chama `set_permission_mode` e `set_model` quando mudaram. `Runs._continue` passa `model` só à porta que o declara; a do Cursor não muda.
- 3.8: `Runs._set_focus` avisa `port.focus(agent_id)` em toda troca de foco; a porta Claude solta o cliente parado fora de foco, e o de uma run que termina fora de foco.
- 3.9: `ResultMessage` entrega `Spend` a `on_spend(conta, sessão, gasto)`, fora do fio; some só a diferença. A gravação em `claude-spend.json` continua sendo a 5.3.

## 2026-12-19 — Correções da revisão de E3 e E2 (claude-na-run)

- **`setting_sources=[]`, não `["project"]` (difere do design D5, D15, D21).** Com `["project"]` o SDK carrega o `.claude/settings.json` da pasta aberta sem confiança: um repositório clonado define `env.ANTHROPIC_BASE_URL` (a chave Claude iria ao atacante) ou hooks `SessionStart` (comando na máquina). Decisão: nenhuma configuração de arquivo vale. Como se obtém «nenhuma fonte»: no SDK 0.2.195 (`types.py` e `subprocess_cli.py`), `None` vira o padrão da CLI (`user` e `project`) e a lista vazia é o modo de isolamento do SDK, que vai como `--setting-sources=` (`is not None`, então `[]` passa). A doc do tipo diz que `[]` serve «quando `cwd` pode não ser confiável: as configurações do projeto podem rodar hooks». Não foi executado o binário: a leitura vazia do lado da CLI só se confirma na task 1.5.
- O `CLAUDE.md` (e o `.claude/CLAUDE.md`) de cada diretório do espaço, ou o `AGENTS.md` quando a pasta não tem `CLAUDE.md`, entra pelo `append` do prompt (`rules.project_memory`, chamado em `ClaudePort._options`): só os arquivos da própria pasta, sem seguir link simbólico para fora, no máximo `RULE_LIMIT` por arquivo, sem seguir `@arquivo`. Com `CLAUDE.md` na pasta, o `AGENTS.md` continua só pela ponte das regras do Cursor (D18). O `env` do subprocesso (chave, `CLAUDE_CONFIG_DIR`, tráfego não essencial) é só o da porta: nenhum arquivo da pasta o altera.
- Consequências: `.claude/agents` e hooks da pasta não valem; comandos e skills de `.claude/` seguem pelo menu `/` e por `read_skill` (a expansão é do workspace, D21). Fica em aberto na 1.5 se a CLI com `--setting-sources=` ainda carrega o `CLAUDE.md` por outro caminho (então ele entraria duas vezes) e se `.mcp.json` da pasta vale sem as configurações.
- Turnos (`ClaudePort`): a conta `sent` ganhou uma trava (`_Session.turns`). `_steer` soma o turno e pede ao cliente dentro dela e desfaz a soma se o `query()` falha; a leitura decide «acabou» dentro da mesma trava, então não espera um resultado que nunca vem nem fecha antes de ler o do turno aceito. Depois do Parar a leitura segue esvaziando o fluxo até o último `ResultMessage` esperado (sem pôr nada no fio); o novo envio espera isso (`DRAIN_SECONDS`) e, se não esvaziar, a sessão é solta e a mensagem seguinte usa `resume`. Premissa nova da 1.5: o CLI entrega o resultado de cada turno direcionado também depois do `interrupt()`; se ele os descarta, o Parar com direcionamento custa `DRAIN_SECONDS` e um 502.
- `_runs` e `_inbox` soltam a run quando ela fecha e o fio foi puxado até o fim (ou, parada, quando a leitura acaba, ou quando o `query()` inicial falha). O `resume` usa o id da sessão, não o da run.
- Lista de modelos Claude (`_claude_model_reader`): vale 24 h (da leitura ou da data de `modelos.json`) e some, com o arquivo, quando a chave da conta muda ou sai. Passado o prazo, falha de rede mantém a lista velha, com nova tentativa só depois de 60 s.
- `PeriodCache` guarda falha (`None`) por `failure_ttl` (60 s), não pelo `ttl` inteiro (a `org_cost` usava 900 s).
- Trazer de outro espaço no espaço Claude recusa o servidor `workspace` (nome reservado, como `_add_server`), conta como «não veio» e avisa o motivo.
- E2a, cópia legada no topo de `accounts.json`: `write_accounts` só grava `name`, `email` e `key` no topo quando a conta ativa é do Cursor; `write_key` e `PlatformKeys.delete` atuam só em conta do Cursor (`existing_cursor_id`: a ativa se for do Cursor, senão a única do Cursor) e nunca sobrescrevem nem apagam registro Claude.

## 1.5 Spike com chave: não feito (2026-12-19)

A pessoa tentou fazer o spike com uma chave de API e não conseguiu seguir: o Console da organização está sem crédito (`$0.00`, sem forma de pagamento), e o plano do claude.ai não paga a API. Por decisão da pessoa, a change foi arquivada com a 1.5 aberta, como aconteceu com a 5.3 da `espacos`. Os pontos marcados `# SPIKE-1.5:` em `claude_run.py` continuam no caminho seguro e sem confirmação. Na máquina, o caminho padrão para o Claude passou a ser o espaço com extensão (`claude-extensao`). Quando houver uma chave com crédito, a conferência pode ser feita numa change nova.
