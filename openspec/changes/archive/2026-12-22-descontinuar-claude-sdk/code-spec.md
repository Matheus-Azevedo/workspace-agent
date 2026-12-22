# Code spec — `descontinuar-claude-sdk`

Rastreio: RF-004, RF-005, RNF-004 / tasks `0.1`–`6.3` (#34)

Linhas lidas em 2026-12-22 sobre `6ab2ba3`, antes de qualquer edição (a fase 4 da `chat-completo` está em `4857d3b`). Caminhos de módulo são de `src/workspace_agent/`.

## 1. Código atual (lido)

### Saem inteiros

- `claude_run.py` — porta `ClaudePort` (`:380`), único import do `claude_agent_sdk` (`:514-520`); importado por `__main__.py:19`.
- `claude_keys.py` — chave da API e Admin, lista de modelos; importado por `__main__.py:18`, `lobby.py:26`, `http.py:31`, `editor_settings.py:15`.
- `claude_spend.py` — gasto em `claude-spend.json`; `__main__.py:20`, `copy_store.py:18`, `editor_settings.py:14`.
- `claude_cost.py` — gasto da organização; `claude_keys.py:10`, `http.py:516,520`.
- `rules.py` — regras do Cursor na run Claude; `editor_settings.py:13`. `__main__.rules_text` (`:721-733`) é outra função e fica.

### Runtime

- `domain.py:96-118` — `PROVIDERS` com `claude`; `CLAUDE_AGENT_PREFIX` (`:101`); `agent_is_of` (`:111-113`); `provider_from` (`:116-118`) manda o desconhecido para `cursor`.
- `__main__.py:81-150` — `MODEL_TTL` e `_claude_model_reader`; `:315,351,379` `list_claude_models`; `:399-409` `claude_space`, `run_key` sem guarda de provedor (`:407`), `choice_key`; `:424` `ClaudePort`; `:431-457`, `:461-468` chave e lista por provedor; `:516-535` ganchos das portas, regras, log e gasto; `:541-552` período e lista Claude; `:330-332` leitura do espaço, onde entra a recusa do descontinuado.
- `runs.py` — mensagens `:134,136`; `EDIT_CLAUDE` `:143`; `CHECKPOINT_*` `:145-147`; tipo `checkpoint` `:237`; `CLAUDE_*` `:324-326`; `read_provider_models` `:400`; `_bind_checkpoint` `:621-624,643-653`; nota `checkpoint_restored` no celular `:720-726`; `_summarizer` e 422 `:786-805`; `agent_is_of` `:804,860,1598,1845`; 422 do `edit` `:862-864`; período `:1314`; Context Usage e rótulos `:1373-1401`; ação `restoreCheckpoint` `:1474-1475`; `focus` da porta (`_set_focus`, só o Claude tem); `model` no `send` da porta (só o Claude declara); limite `:1653,1764`; `_editor_summarize` `:1802`; `_rewind`, `_restore_checkpoint` `:1824-1891`; `disabled` do Summarize `:2146-2148`.
- `chat.py` — `CHECKPOINT_NOTE` `:29,782`; `default`/`detail` de `chip_label` e `model_rows` `:233-260` (só o Claude passa); `data-checkpoint` `:795-806,962-966`; `modelsLabel` `:1081`; `ExitPlanMode` `:1301,1308`.
- `http.py` — `:31` import; `:198-199,270` `choice_key`; `:516-534` `org_cost`, catálogo e confirmações do Claude; `:741-747` `_cursor_key` (guarda positiva, fica).
- `models.py:63-91` — parâmetro `key` de `load_choice`/`save_choice`.
- `copy_store.py` — `:114-118` `admin_key_of`; `:185` comentário; `:212` limpeza de `key`/`adminKey` (fica); `:268` topo só com conta `cursor` (fica); `:371-372` `forget_spend`.
- `commands.py` — `.claude` em `:33,48-49,59-100,150-161,183-200`; parâmetro `provider` de `listed_commands` e `expand_command` (`:58,230`).
- `plugins.py` — catálogo Claude `:18-22,68-71,156-232`; `install_claude` `:386-408`. `_sparse_copy`/`_clone_repo` (`:411-436`) aceitam `ref`, que só o Claude passa.
- `editor_settings.py` — imports `:13-17`; frases `:115-131`; `toggleCursorRules` `:160,488-489`; `claude_skills` `:185-187,309-311`; ganchos `:339,362-369`; ações Admin `:498-501`; Trocar Claude `:528-529,568-590`; Admin e `_claude_detail` `:592-691`; Detalhes `:756-779`; `org_cost` `:1029`; `RESERVED_SERVER` `:88,1085,1411-1415,1430-1433`; catálogo `:1214-1221,1258-1259,1290-1300,1382`; `cursorRules` `:1525-1526,1583,1599,1616-1617,1659-1680`; skills por provedor `:1578-1579,1607-1629`; `_usd`, `_tokens_text`, `_updated` `:1876-1915`.
- `usage.py:126-133` — `forget`/`seed` de `PeriodCache`; `seed` só a chave Admin usa.
- `lobby.py` — `:26,82-84,169,191` confirmação Claude; `:79` rótulos; `:286` `_choices`; `:467` criar espaço; `:599-602,617-634` `_add_claude_account`; `:713,719-721` aviso de Apagar.
- `spaces.py:57,119,170` — leem e gravam o provedor por `provider_from`; `:150-170` `create_space` não recusa.
- `guide.py` — `_spaces` `:414`, `_folders` `:423`, `_space_conversations` `:426`, `_collect` `:454`, `_commands` `:478`, `_create` `:487`, `_owner`/`_agent` `:516-533`, `_stored_lists` `:536`, `_united` `:544`.
- `pyproject.toml:8`; `scripts/instalar:41,48,216,223-232`; `README.md:24`.

### Front e desenho

- `editor-extension/chat.html` — CSS `sem-editar` `:461-466` e checkpoint `:498-590`; `:1956-1960` «Padrão»; `:2000-2002` `restaura`; `:3330-3331`; funções `:3396-3525`; `:3600,3728-3732,3760`; `:3833-3837` `provedor`/`modelsLabel`; `:3870` `restoreCheckpoint`; eventos `:4274-4297`.
- `editor-extension/extension.js` — prazo `restore` `:52-53,63,78`; `modelsLabel` `:94`; `acao` `:319`.
- `editor-extension/configuracoes.html` — `.uso-claude` `:483-489`; Admin `:949-951,1029`; `fichaClaude` `:1286-1344`, `:1378`; `:1829`; regras e frase `:1884-1901`.
- `editor-extension/inicio.html` — método Claude `:495,502,552-561`; `:1170`; `:1185-1191`.
- `docs/design/editor.html` — `.uso-claude` `:50-57`; `sem-editar` e checkpoint `:2042-2170`; slash desabilitado `:2766-2779`; botão «Claude» `:3304`; comentários `:3650-3662,3738,3749-3752`; `fichaClaude` `:5053-5074,5094-5095`; `:5579,5588-5590`; `:5799-5803`; `restaura` `:5889-6087`; `:6165,6284,6569-6576,6663-6665`; eventos `:6934-6956`.
- `docs/design/inicio.html` — método Claude `:706-752`; Contas e Apagar `:976-1108`.

## 2. ANTES / DEPOIS

### Fase 0 — ADR e desenho

**DEPOIS:** ADR-008; ADR-005 «Substituída pela ADR-008»; ADR-007 e `docs/README.md` apontam para ela. `inicio.html`: sem método «Claude», espaço e conta «descontinuado». `editor.html`: sem provedor «Claude», `fichaClaude`, checkpoint, `sem-editar`, item desabilitado do Summarize e estado «sem estimativa». `design.md` sem «A decidir»; deltas de `espacos` (aviso da chave Admin) e `chat-do-editor` (`modelsLabel`).

### Fase 1 — checkpoint

**ANTES:** `RunLine("checkpoint")` grava `extra.uuid` na linha `user`; botão nas duas telas; `restoreCheckpoint` → `rewind`.
**DEPOIS:** some tudo. Linha antiga com `extra.uuid` carrega (o `extra` é genérico em `_line_from_json`) e o `uuid` não é lido; a linha `status` `checkpoint_restored` carrega, fica fora de `_MARKED_STATUS` (não é desenhada) e continua filtrada em `Runs.follow` (não vai ao celular).

### Fase 2 — runtime

**ANTES (`domain.py`):** `PROVIDERS = ("cursor", "claude", "claude-extension")`.
**DEPOIS:**

```python
PROVIDERS = ("cursor", EXTENSION_PROVIDER)
RETIRED_PROVIDERS = ("claude",)
# provider_from aceita PROVIDERS + RETIRED_PROVIDERS; quem cria consulta só PROVIDERS.
```

**ANTES (`__main__.py:405-407`):** `read_key` só Cursor; `run_key` de qualquer provedor vai ao `Runs`.
**DEPOIS:** um só `read_key`, com guarda positiva `found.provider == "cursor"`, para `Runs` e rotas do celular. Porta: `run_port or SdkPort()`.
**DEPOIS (`runs.py`):** sem ramo por provedor: `port.summarize` direto, `edit` sempre semeia agente novo, Context Usage, período e Composer sempre.
**DEPOIS (`editor_settings.py:756`):** `cursor = account["provider"] == "cursor"`; consumo só com ela.
**DEPOIS:** módulos apagados; `commands.py` sem o parâmetro `provider`; `plugins.py` sem catálogo, `install_claude` e `ref`; `pyproject.toml` só com `cursor-sdk`; `instalar` sem pacote e binário do Claude.

### Fase 3 — legado

**ANTES:** `create_space` e Escolher conta aceitam conta `claude`; o espaço `claude` sobe.
**DEPOIS:** `spaces.create_space` e `lobby` (`_create_space`, `_choose_account`, `_choices`) recusam `RETIRED_PROVIDERS`; `editor_settings._replace_key` recusa Trocar; documento do Início com `discontinued` em espaço e conta (e aviso de `adminKey`, sem o valor); `__main__.start` sai antes do lock ou de qualquer gravação (`:330-332`); `guide.py` filtra em `_folders`, `_collect`, `_stored_lists`/`_united` e responde 409 em `_create`, `_commands` e `_agent`; a origem de «Trazer» continua (`editor_settings._other_spaces`).

### Fase 4 — front

**DEPOIS:** `chat.html` sem `provedor`, `sem-editar`, `rotuloModelos` e `aria-disabled` do Summarize; `configuracoes.html` sem `fichaClaude`, Admin, `.uso-claude` e regras; `inicio.html` como no desenho; `extension.js` sem `modelsLabel`.

### Fases 5 e 6

**DEPOIS:** tasks `5.1`–`5.7` e `6.1`–`6.3` como no `tasks.md`.

## 3. Arquivos impactados

| Path                                                                                      | Alteração                |
| ----------------------------------------------------------------------------------------- | ------------------------ |
| `docs/adr/ADR-008-…`, `ADR-005`, `ADR-007`, `docs/README.md`                              | criar / editar (fase 0)  |
| `docs/design/inicio.html`, `editor.html`                                                  | editar (fase 0)          |
| `claude_run.py`, `claude_keys.py`, `claude_spend.py`, `claude_cost.py`, `rules.py`        | apagar                   |
| `domain.py`, `__main__.py`, `runs.py`, `chat.py`, `http.py`, `models.py`, `copy_store.py` | editar (fases 1-2)       |
| `commands.py`, `plugins.py`, `editor_settings.py`, `usage.py`, `keys.py`                  | editar (fase 2)          |
| `lobby.py`, `spaces.py`, `guide.py`, `__main__.py`, `editor_settings.py`                  | editar (fase 3)          |
| `pyproject.toml`, `scripts/instalar`, `README.md`                                         | editar (fase 2)          |
| `editor-extension/chat.html`, `extension.js`                                              | editar (fases 1 e 4)     |
| `editor-extension/configuracoes.html`, `inicio.html`                                      | editar (fase 4)          |
| `tests/test_descontinuar_claude.py`                                                       | criar (fases 1, 2 e 5)   |
| `tests/test_chat_completo_4_checkpoint.py`                                                | apagar (fase 1)          |
| `tests/fake_ports.py`, `fake_sdk.py`, `test_fake_sdk_chat_completo.py`                    | editar (fase 1)          |
| demais de `tests/` (lista no `design.md`)                                                 | apagar / editar (fase 5) |

## 4. Testes

Uma linha por cenário dos deltas. «novo» é `tests/test_descontinuar_claude.py`. Só rodam com «testar».

| Spec / cenário                           | WHEN                                           | THEN                                                          | Onde (task)                                |
| ---------------------------------------- | ---------------------------------------------- | ------------------------------------------------------------- | ------------------------------------------ |
| chat · Só o Cursor                       | pasta com `.claude/` e `.cursor/`              | menu só do Cursor; `/revisar` sem expansão; `.claude` intacto | `test_skills_claude` (5.2)                 |
| chat · Linha antiga                      | fio com `uuid` e `checkpoint_restored`         | abre; sem botão nem nota, nem no celular                      | novo (1.5)                                 |
| chat · Só as linhas contáveis            | 400 chars, modelo com `context`                | `~Conversation` ≈ 100, percentual                             | `test_chat_completo_1` (5.3)               |
| chat · Modelo sem limite                 | modelo sem `context`                           | «~N tokens», anel vazio                                       | `test_chat_completo_1*` (5.3)              |
| chat · Só o que mudou                    | `rev` atual, só `contextUsage`                 | só ele e os voláteis                                          | `test_chat_completo_eficiencia` (5.3)      |
| chat · Ausente é igual                   | documento sem `models`                         | tela mantém a lista                                           | `test_chat_completo_eficiencia` (5.3)      |
| chat · Cliente sem rev                   | pedido sem `rev`                               | todos os campos                                               | `test_chat_completo_eficiencia` (5.3)      |
| chave · Sem troca na janela              | abrir a aba de conta                           | Detalhes, sem lista                                           | `test_chave` (existe)                      |
| chave · Espaço nasce com o provedor      | criar com conta Cursor                         | `provider: cursor`                                            | `test_espacos` (existe)                    |
| chave · Escolher conta do mesmo provedor | conta apagada                                  | só contas Cursor                                              | `test_contas_claude` → novo (5.5)          |
| chave · Espaço migrado                   | `espaco.json` sem provedor                     | é do Cursor                                                   | `test_contas_claude` (fica, 5.2)           |
| extensão · Conta no Novo espaço          | método Extensão                                | sem `key`, sem rede                                           | `test_extensao_conta` (existe)             |
| extensão · Pasta sob a raiz              | criar com pasta própria                        | `contas-claude/<id>/` `0700`                                  | `test_extensao_conta` (existe)             |
| extensão · Conta padrão                  | opção padrão                                   | `configDir: default`, `~/.claude` intacto                     | `test_extensao_conta` (existe)             |
| extensão · Só uma padrão                 | segunda conta                                  | sem a opção                                                   | `test_extensao_conta` (existe)             |
| extensão · Dois métodos                  | Adicionar conta                                | Extensão e Cursor                                             | novo (5.5)                                 |
| extensão · Espaço nasce                  | criar com «Plano»                              | `claude-extension`, Abrir                                     | `test_extensao_conta` (existe)             |
| extensão · Duas contas                   | dois espaços abertos                           | `CLAUDE_CONFIG_DIR` por conta                                 | `test_extensao_janela` (5.7)               |
| extensão · Mesma conta                   | dois espaços                                   | mesma pasta                                                   | `test_extensao_janela` (5.7)               |
| extensão · Escolher conta                | há conta `claude` legada                       | só a de extensão                                              | novo (5.5)                                 |
| config · Detalhes                        | aba de conta Cursor                            | consumo, Trocar, sem a chave                                  | `test_configuracoes`/`test_chave` (existe) |
| config · Consumo ilegível                | leitura falha                                  | aviso e link                                                  | `test_configuracoes` (existe)              |
| config · Arquivo de hoje                 | conta sem `provider`                           | é Cursor                                                      | `test_contas_claude` (fica)                |
| config · Topo sem a chave legada         | `active` numa conta `claude`                   | topo sem `key`                                                | `test_contas_claude` (fica)                |
| config · Copiar sem token                | trazer de Loja                                 | desligado, sem `oauth`/`secret`                               | `test_mcp_claude` reescrito (5.2)          |
| config · Origem descontinuada            | trazer de espaço legado                        | `lint` desligado; origem intacta                              | novo (5.4)                                 |
| config · Nome repetido                   | `postgres` nos dois                            | não muda                                                      | `test_mcp_claude` reescrito (5.2)          |
| config · Plugin copiado                  | plugin do catálogo                             | cópia desligada                                               | `test_mcp_claude` reescrito (5.2)          |
| config · Origem apagada depois           | apagar Loja                                    | plugin continua                                               | `test_mcp_claude` reescrito (5.2)          |
| config · Catálogo do Cursor              | buscar                                         | só `cursor/plugins`                                           | novo (5.5)                                 |
| config · Skills Cursor                   | abrir Skills                                   | quatro grupos, sem interruptor                                | novo (5.5)                                 |
| espaços · Legado não abre                | `provider: claude` no Início e pedido de abrir | descontinuado; nenhum runtime nem escrita                     | novo (5.4)                                 |
| espaços · Lançador antigo                | `--espaco` legado                              | sai sem gravar, com a frase                                   | novo (5.4)                                 |
| espaços · Conta legada não vira Cursor   | conta `claude`                                 | registro e espaço seguem `claude`; chave não sai              | novo (2.1, 5.5)                            |
| espaços · Chave Admin parada             | conta com `adminKey`                           | aviso, sem o valor                                            | novo (5.4)                                 |
| espaços · Criar recusado                 | `addAccount`/criar espaço `claude`             | recusa, nada gravado                                          | novo (5.5)                                 |
| espaços · Apagar pela pessoa             | Apagar espaço legado                           | pasta e lançador saem                                         | novo (5.4)                                 |
| guia · Listas sem o legado               | pastas, conversas, modelos                     | só o Cursor                                                   | novo (5.4)                                 |
| guia · Run recusada                      | `POST /runs` no legado                         | 409, sem runtime                                              | novo (5.4)                                 |
| run · Sem o pacote                       | `sys.modules["claude_agent_sdk"] = None`       | runtimes, guia e Início respondem                             | novo (5.6)                                 |
| run · Espaço Cursor                      | enviar                                         | adaptador do Cursor                                           | `test_run` (existe)                        |
| run · Modelo que o espaço não tem        | celular escolhe fora da lista                  | escolha do espaço, 201 sem chave                              | `test_modelos`/`test_celular` (existe)     |
| run · Best-of-n                          | `/best-of-n`                                   | um checkout por modelo                                        | `test_melhorias` (existe)                  |
| run · Bridge pendurada                   | chamada sem resposta                           | prazo; Parar noutra responde                                  | `test_chat_confiavel` (existe)             |
| run · Resumo gravado                     | `SDKSummaryMessage`                            | linha `summary`                                               | `test_chat_completo_2_summarize` (5.3)     |
| run · Erros tipados                      | `ConfigurationError`/`BadRequestError`         | mensagem, fio igual                                           | `test_chat_completo_2_summarize` (existe)  |
| run · Prazo do resumo                    | `summarize` pendurado                          | erro de prazo                                                 | `test_chat_completo_2_summarize` (existe)  |
| run · Run terminal                       | subir com `running`                            | eventos e estado real                                         | `test_chat_completo_4_reanexar` (5.3)      |
| run · Um só consumidor                   | reanexar disputa o pull                        | um stream                                                     | `test_chat_completo_4_reanexar` (existe)   |
| run · Fio e gravação truncados           | `edit`                                         | fio e disco truncados                                         | `test_chat_completo_2_editar` (existe)     |
| run · Fila descartada                    | `edit` com fila                                | «Fila descartada»                                             | `test_chat_completo_2_editar` (existe)     |

## 5. Riscos

- Chave da Anthropic lida como Cursor → `RETIRED_PROVIDERS` e guardas positivas; teste da 2.1.
- Entre a fase 2 e a 3.3, um espaço `claude` sobe o runtime com a porta do Cursor e pode regravar conversas dele → sem chave (guarda positiva); a 3.3 fecha a recusa antes do commit. Nenhum espaço desta máquina é `claude`.
- Entre a fase 2 e a 3.1, uma conta `claude` legada ainda cria espaço → 3.1.
- Ordem de arquivamento: a `chat-completo` arquiva antes.
- Cortar teste junto com código esconde regressão do Cursor → 5.1 antes da 5.2.

## 6. TBD

- Campo `provider` do documento do chat: depois da 4.1 nenhuma tela o lê; decidir na 4.1 se sai (há teste que o lista em `test_chat_completo_eficiencia.py:483`).
- Redação final do aviso de «descontinuado» no Início: proposta no desenho (`inicio.html`).

## 7. Registro do apply

### Primeira leva (tasks 0.1–2.7), 2026-12-22

**Decisões e valores**

- `PROVIDERS = ("cursor", "claude-extension")`, `RETIRED_PROVIDERS = ("claude",)`; só `provider_from` aceita os dois conjuntos.
- Um só `read_key` em `__main__`, guardado por `found.provider == "cursor"`, para `Runs` e para as rotas do celular. O `run_key` sem guarda saiu: com a porta do Cursor, ele levaria a chave da Anthropic à run.
- `editor_settings._replace_key` recusa (`unavailable`) conta que não é `cursor` **antes** do `confirm`. Adianta um pedaço da `3.1`: sem a guarda, a chave digitada numa conta legada iria a `api.cursor.com`.
- `runs.py` sem `_summarizer`: porta sem `summarize` vira 502 pelo `explain`, e o item do menu `/` nunca sai desabilitado.
- `runs.provider` e o campo `provider` do documento ficam (o `chat.html` ainda lê). Saiu de `_readers`.
- `_set_focus` não avisa mais a porta e `_continue` não passa `model` ao `send`: só a porta Claude tinha os dois.
- `commands.py` sem o parâmetro `provider`; a dedupe por (projeto, nome) fica, agora «vale o primeiro».
- `usage.PeriodCache` voltou ao que era antes do #22: sem `failure_ttl` e sem `seed`, que só a chave Admin usava.
- `lobby.py`: saíram `_add_claude_account`, `confirm_claude` e as frases; `addAccount` com `claude` cai na recusa de provedor.
- `installer.py` (rótulo do passo `pacote`) também mudou, junto do `scripts/instalar`.

**Desenho**

- `editor.html` perdeu também o CSS e a lógica de item desabilitado do menu `/`, o estado «Sem estimativa neste espaço» e o `sem-editar`.

**Validação (sem `pytest`)**

- `py_compile` de `src` e `tests`; import de todos os módulos; `claude_agent_sdk` fora de `sys.modules`.
- `node --check` do `extension.js`; sintaxe dos scripts inline de `chat.html` e `editor.html`; Prettier.
- Fumaça avulsa em diretório temporário: fio antigo com checkpoint, menu `/`, conta legada e runtime Cursor sem o pacote.
- `tests/test_descontinuar_claude.py` foi escrito e compila; não foi rodado.

**Pendente para as fases 3 a 6**

- Espaço `claude` legado ainda abre (porta do Cursor, sem chave) e pode regravar os arquivos dele (`3.3`); conta `claude` legada ainda cria espaço e entra em Escolher conta (`3.1`, `3.2`, `3.4`).
- `inicio.html` ainda oferece o método «Claude» (o `lobby` recusa); `configuracoes.html` e `chat.html` têm os ramos mortos (`4.x`).
- Testes que não importam ou que esperam o provedor: `test_claude_run`, `test_claude_adaptador`, `test_porta_claude`, `test_gasto_claude`, `test_modelos_claude`, `test_contas_claude`, `test_skills_claude`, `test_mcp_claude`, `fake_claude` e os do fake em `test_fake_sdk_chat_completo` (`5.2`); `test_chat_completo_1` (importa `test_porta_claude`), `test_chat_completo_2_summarize`, `test_chat_completo_4_reanexar`, `test_extensao_regressao` (`ClaudePort`); `test_extensao_conta` (passa `confirm_claude` ao `Lobby` e cria espaço `claude`); `test_chat_completo_2_editar` (`EDIT_CLAUDE`); `test_chat_completo_2_front` (`sem-editar` e item desabilitado, também no `editor.html`); `test_chat_completo_eficiencia` (`modelsLabel`); `test_instalar` e `test_aplicativo` (dependência `claude-agent-sdk`).

### Fases 3 a 6, 2026-12-22

A lista «Pendente para as fases 3 a 6», acima, está resolvida. O que ela não cobria está aqui.

**Decisões e valores**

- `domain.RETIRED_NOTE` é a frase única («O provedor Claude foi descontinuado. Crie um espaço com a Extensão do Claude.») e `domain.is_retired` o único teste. Início, linha de comando, atalho e guia usam a mesma.
- `spaces.create_space` devolve `discontinued` para conta aposentada; `__main__.start` levanta `spaces.SpaceRetired` antes do lock e de qualquer gravação; a linha de comando imprime a frase e sai com 2.
- `lobby.RETIRED_SPACE_REFUSED` inclui `renameSpace`, além das ações da `3.2`: o design diz que no espaço só sobra Apagar espaço. `renameAccount` de conta aposentada também é recusado.
- O Início não consulta o lock do espaço aposentado. Rótulo do provedor: «Claude (descontinuado)». Conta com `adminKey`: a frase ganha «Há uma chave Admin gravada nesta conta; Apagar a remove.»; o valor não sai no documento.
- `scripts/abrir-janela` reconhece o espaço aposentado pelo `espaco.json` e abre o Início com a frase.
- Guia: `/pastas`, `/conversas` e `/modelos` usam só os espaços visíveis. Do aposentado só o índice `conversations.json` é lido, para as rotas de um agente dele darem 409.
- O campo `provider` dos documentos do chat e de Skills saiu (nada mais o lê).

**Desvios**

- `_Setup` não foi movido (`5.1`): o único teste que sobraria usando-o era só do provedor, e saiu junto.
- `test_contas_claude.py`, `test_skills_claude.py` e `test_mcp_claude.py` foram reescritos com o que sobra (legado e Cursor); os nomes dos arquivos ficaram.
- `5.7`: o teste novo confere `CLAUDE_CONFIG_DIR` e `.claude/` intocado; conta por `configDir` e sessões no celular seguem cobertas pelos `test_extensao_*`.
- `inicio.html` do desenho ganhou a nota da conta descontinuada; o texto do diálogo de Apagar do produto foi ajustado.

**Validação (sem `pytest`)**

- `py_compile` de `src` e `tests`; import de todos os módulos de teste; `workspace_agent.__main__` sem `claude_agent_sdk` em `sys.modules`.
- `node --check` do `extension.js` e dos scripts inline das páginas; `sh -n scripts/abrir-janela`; Prettier nos arquivos tocados.
- Checagem estática de imports, nomes removidos e assinaturas chamadas pelos testes.
- Fumaça avulsa em diretório temporário: Início, recusas, runtime, linha de comando, atalho, guia, «Trazer de outro espaço», arquivos do legado inalterados e, com `sys.modules["claude_agent_sdk"] = None`, runtime Cursor, runtime da extensão e Início.
- Nenhum teste foi executado; os ajustados e os novos aguardam `testar` (`7.2`).

### Teste e fechamento (2026-12-22)

«testar»: suíte inteira 938 passed e 3 failed, só as três conhecidas e fora do escopo (`test_12_5`, `test_domain_records_run_without_sdk` e o teste de «Ativa» em `test_extensoes.py`). Nenhuma regressão. A contagem caiu de 1131 para 938 porque os testes do provedor removido saíram. As telas não foram abertas no navegador.

A PR 36 foi mergeada no branch da PR 35 depois de a 35 já estar na `main`, então o código não chegou na `main`; foi aberta uma PR nova direto para a `main`.

### Teste manual (2026-12-22)

A pessoa informou que testou tudo no editor real e pediu para fechar o registro. Sem defeito relatado; resultados por ponto não foram passados. As telas, que não tinham sido abertas antes, ficam cobertas por esse teste, sem detalhe registrado.
