## Context

O provedor é fixo no espaço (ADR-006). Há três: `cursor`, `claude` (ADR-005, spec `claude-na-run`) e `claude-extension` (ADR-007, spec `claude-extensao`). Esta change tira o `claude`.

Inventário feito em 2026-12-22 sobre a árvore de trabalho, que tem a fase 4 da `chat-completo` ainda sem commit. Os números de linha valem para essa árvore; reler antes do apply.

## Goals / Non-Goals

**Goals:** nenhum caminho do processo importa `claude_agent_sdk`; nenhuma chave da Anthropic sai do disco para lugar algum; dado antigo continua no disco e não quebra a subida; o espaço `claude-extension` e o `cursor` se comportam como hoje.

**Non-Goals:** os do `proposal.md`.

## Decisions

1. **Legado não se apaga, se marca.** Espaço ou conta já gravados com `provider: "claude"`: o Início mostra «descontinuado», com a orientação de criar um espaço `claude-extension`, e não abre o espaço (nem pelo Início, nem pelo atalho, nem pelo guia). `espaco.json`, `conversations.json`, `conversations/`, `espacos/<id>/claude/` e `accounts.json` ficam intactos. No espaço sobra Apagar espaço (pedido pela pessoa, com confirmação); na conta sobram Sair e Apagar. Somem Abrir, Escolher conta, Editar diretórios, Recriar atalho e Trocar. O servidor recusa criar conta ou espaço `claude`, dar conta `claude` a um espaço e trocar a chave de uma conta `claude`.
   - Alternativa descartada: migrar o espaço para `claude-extension`. A conversa do `claude-agent-sdk` e a conta por chave não têm equivalente na extensão (conta por pasta, sessão dela).
   - Alternativa descartada: apagar no primeiro boot. Perde histórico sem a pessoa pedir.

2. **Restore checkpoint sai inteiro.** Botão, confirmação, ação `restoreCheckpoint`, `ClaudePort.rewind`, linha `checkpoint` com `uuid`, nota `checkpoint_restored`, o desenho em `editor.html`, o botão desabilitado no Cursor e `tests/test_chat_completo_4_checkpoint.py`. Linhas antigas com `extra.uuid` ou `checkpoint_restored` gravadas em disco continuam legíveis: carregam sem erro, o `uuid` é ignorado e a nota não é desenhada nem vai ao celular.
   - Alternativa descartada: manter o botão desabilitado no Cursor. Sem nenhum provedor que restaure, o botão não diz nada de útil.

3. **Tasks 2.14, 2.15 e 4.8 da `chat-completo` descartadas.** Já registradas no `tasks.md` dela pelo agente principal.

4. **Sem ramo por provedor no chat.** `provedor === "claude"` no `chat.html` e os ramos do `runs.py` (Context Usage oculto, «Editar» oculto, 422 do `edit` e do `summarize`) somem; o comportamento é o do Cursor.
   - Alternativa descartada: deixar os ramos mortos. Ficam sem teste e confundem o próximo provedor.

5. **Dependência fora.** `claude-agent-sdk` sai do `pyproject.toml`, e o processo não importa o módulo em nenhum caminho. O `scripts/instalar` deixa de conferir o pacote e o binário (senão a conferência do pacote falha para sempre, com a versão vazia). Um `.venv` antigo pode continuar com o pacote instalado.
   - Alternativa descartada: dependência opcional (`extras`). Não há código que a use.

6. **Specs e ADR.** `claude-na-run` vai inteira para REMOVED. A ADR-008 «Descontinuar o provedor claude» substitui a ADR-005; a ADR-005 ganha «Substituída pela ADR-008» e não é apagada. A ADR-008 também desfaz a exceção ao item 1 da ADR-001 e ao item 4 da ADR-004 («sem outro SDK») e ajusta as referências da ADR-007 ao ADR-005.
   - Alternativa descartada: apagar a ADR-005. Some o motivo do que ficou no disco.

7. **`claude` continua reconhecido como provedor descontinuado.** `provider_from` (`domain.py:116-118`) devolve `cursor` para o que não está em `PROVIDERS`. Tirar `claude` da tupla sem mais nada faria uma conta Claude legada ser lida como Cursor, e a chave da Anthropic iria para `api.cursor.com`; o `write_space` (`spaces.py:119`) ainda regravaria o espaço como `cursor`. Então: `PROVIDERS = ("cursor", "claude-extension")`, `RETIRED_PROVIDERS = ("claude",)`, `provider_from` aceita os dois e quem cria consulta só `PROVIDERS`. As guardas que dão chave a `api.cursor.com` continuam positivas (`== "cursor"`): `http.py:743-748`, `editor_settings.py:1720-1724`, `__main__.py:403-405`, `copy_store.py:185-197` e `:268`, `keys.py:98` e `:196`. A guarda `claude = account["provider"] == "claude"` de `editor_settings.py:756-758` vira guarda positiva de Cursor, não some.
   - Alternativa descartada: tratar `claude` como desconhecido (vale `cursor`). Vaza chave.

8. **O celular não vê o espaço descontinuado** (suposição a rever). O guia o tira de `GET /pastas`, `/conversas` e `/modelos` (o `modelos.json` dele tem modelos Claude e entraria na lista unida, `guide.py:536-541`), e responde 409 com a frase de descontinuado a `POST /runs` por nome e às rotas de um agente dele, sem subir runtime.
   - Alternativa descartada: listar só leitura. Ler o fio exige subir o runtime do espaço, que deixa de existir.

9. **O runtime recusa subir.** `__main__.start` de um espaço descontinuado sai antes de gravar qualquer coisa (como `SpaceMissing`, `__main__.py:332`), e o atalho antigo mostra a frase.
   - Alternativa descartada: abrir a janela só com um aviso. Exige manter um runtime sem porta só para isso.

10. **Espaço descontinuado continua origem de «Trazer de outro espaço».** É o jeito de levar MCP e plugins para um espaço Cursor sem apagar nada. A cópia não lê chave.
    - Alternativa descartada: escondê-lo. A pessoa refaria os servidores à mão.

## Inventário

### `src/workspace_agent/`: sai inteiro

| Arquivo                                                   | Linhas | Quem importa                                                           |
| --------------------------------------------------------- | ------ | ---------------------------------------------------------------------- |
| `claude_run.py`                                           | 989    | `__main__.py:19`                                                       |
| `claude_keys.py` (chave da API e Admin, lista de modelos) | 111    | `__main__.py:18`, `lobby.py:26`, `http.py:31`, `editor_settings.py:15` |
| `claude_spend.py`                                         | 141    | `__main__.py:20`, `copy_store.py:18`, `editor_settings.py:14`          |
| `claude_cost.py`                                          | 154    | `claude_keys.py:10`, `http.py:516,520`                                 |
| `rules.py` (regras do Cursor na run Claude)               | 204    | `editor_settings.py:13,1658-1680`, ligado em `__main__.py:521-525`     |

`__main__.rules_text` (`__main__.py:721-735`) é outra função, do Context Usage, e fica.

### `src/workspace_agent/`: cortes

| Arquivo              | O que sai ou muda                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `__main__.py`        | `:18-20` imports; `:81` `MODEL_TTL` e `:84-153` `_claude_model_reader`; `:315,351,379` `list_claude_models`; `:399-409` `claude_space` e `choice_key`; `:424` `ClaudePort`; `:431-457` `choice_key`; `:461-468` leitor e chave das rotas do celular; `:516-535` ramos `ClaudePort`, `record_spend`; `:541-552` período e lista Claude                                                                                                                                                                                                                                     |
| `domain.py`          | `:98` `PROVIDERS` (decisão 7); `:100-101` `CLAUDE_AGENT_PREFIX`; `:111-113` `agent_is_of` (a decidir); `:116-118` `provider_from`                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| `runs.py`            | `:134-147` mensagens `claude`, `rewind`, `EDIT_CLAUDE`, `CHECKPOINT_*`; `:237` tipo `checkpoint`; `:324-326` `CLAUDE_*`; `:397-400` comentários e `read_provider_models`; `:621-624,643-654` `_bind_checkpoint`; `:720-725` estado `checkpoint_restored`; `:786-803` `_summarizer` e 422; `:862-864` 422 do `edit`; `:994,1049` comentários; `:1314` período; `:1373-1401` Context Usage, `model`, `modelsLabel`, `models`; `:1474-1475` ação; `:1653-1655` e `:1764-1766` limite do período; `:1802,2146-2148` Summarize; `:1824-1891` `_rewind` e `_restore_checkpoint` |
| `chat.py`            | `:29` `CHECKPOINT_NOTE`; `:782` estado `checkpoint_restored`; `:795-806,962-966` `data-checkpoint`; `:1081` e `:1301,1308` (a decidir)                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `commands.py`        | `:33,48-49,64-91,94,150-161` leitura de `~/.claude/commands`, `.claude/commands` e `.claude/skills`                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `plugins.py`         | `:18-22,68-69` catálogo da Anthropic; a partir de `:156` `claude_catalog` e `_claude_row`; a partir de `:386` `install_claude`                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `editor_settings.py` | `:14-15` imports; `:88` `RESERVED_SERVER`; `:115-127` frases; `:160` `toggleCursorRules`; `:185-187,308-311` `claude_skills`; `:339,362-368` ganchos; `:488-501` ações; `:528-529` e `:568-690` Trocar, chave Admin, `_claude_detail`; `:756-779` Detalhes; `:1029` `org_cost`; `:1085,1411-1433` nome reservado; `:1214-1221,1258-1300,1382` catálogo; `:1578-1579,1608-1617` skills; `:1629-1680` regras                                                                                                                                                                |
| `lobby.py`           | `:26,82-84,169,191` confirmação da chave; `:79` rótulo (fica, com «descontinuado»); `:286` `_choices`; `:467` criar espaço (recusar); `:599-602` e `:617-634` `_add_claude_account`; `:713,719-721` aviso de Apagar (fica, legado)                                                                                                                                                                                                                                                                                                                                        |
| `http.py`            | `:31` import; `:198-199,270` `choice_key`; `:516,520,530,533-534` `org_cost`, catálogo, confirmações                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `models.py`          | `:63,91` parâmetro `key` de `load_choice` e `save_choice`                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| `copy_store.py`      | `:18` e `:372` `forget_spend`; `:114-118` `admin_key_of`. `:212` (`key`, `adminKey` na limpeza de segredo) **fica**                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| `guide.py`           | `:423-424,478-534,536-553` filtrar o descontinuado (decisão 8)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| `spaces.py`          | `:150-170` `create_space` recusa; `:57,119` preservam `claude` lido                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |

### O que é da extensão e **fica**

- `extension_account.py`, `extension_install.py`, `extension_runs.py`, `extension_sessions.py`: sem corte.
- Conta por `configDir`, `contas-claude/<id>/`, `CLAUDE_CONFIG_DIR`, `default_folder_warning`.
- `window.py:64-82`: limpeza de `ANTHROPIC_*`, `CLAUDECODE` e `CLAUDE_CODE_*` do ambiente da janela.
- `copy_store.py:435-441` e `:515`: ajustes `claudeCode.*` e `rightHalf: claudeEditor`.
- `__main__.py:190-231,660-705`: janela e instalação da extensão.
- `extension.js`: grupo Claude, `openClaudePanel`, guardião das abas. `extensao.html` inteiro.
- `EXTENSION_AGENT_PREFIX`, `is_extension`.
- `~/.claude/commands` e `.claude/` das pastas: a extensão os lê por conta própria. O app só os lia para o provedor `claude`; no espaço com extensão `GET /comandos` já responde vazio (spec `claude-extensao`). O app para de ler e não apaga nada.

`questions.py` e `mcp_servers.run_config` também ficam: o Cursor usa.

### `editor-extension/`

- `chat.html`: CSS `:461-467` (`sem-editar`) e `:498-590` (checkpoint e confirmação); `:1520` comentário; `:1956-1960` «Padrão» por provedor; `:2000-2002` `restaura`; `:2493` comentário; `:3330-3331`; `:3396-3525` funções do checkpoint; `:3600,3729-3732,3760` restos de `restaura`; `:3837` botão do Context Usage; `:3870` `restoreCheckpoint`; `:4274-4297` eventos.
- `extension.js`: `:52,78,319` prazo `restore`; `:94` `modelsLabel` (a decidir).
- `configuracoes.html`: `:483-489` `.uso-claude`; `~:949-951,1028-1029` chave Admin; `:1286-1344` `fichaClaude`, e `:1378`; `:1829` rótulo na lista de origem (vira «Claude (descontinuado)»); `:1884-1901` regras do Cursor e frase das skills.
- `inicio.html`: `:495,502,552-561` método «Claude»; `:1170` frase de Contas; `:1190-1191` Apagar (fica para o legado). Entra o estado «descontinuado» de espaço e conta.

### Desenho, instalação e docs

- `docs/design/editor.html`: `:50-60` `.uso-claude`; `:2042-2125` «Editar» e checkpoint; `:2766`; `:3297-3305` botão de provedor «Claude»; `:3650-3661,3738,3749`; `:5053-5065` `fichaClaude`, `:5094-5095`; `:5579-5588`; `:5799`; `:5889-6060`; `:6159-6165,6284`; `:6569-6576`; `:6663-6665`.
- `docs/design/inicio.html`: `:662-731` método «Claude»; `:982-1084` Contas e Apagar. `docs/design/README.md:9,26`.
- `pyproject.toml:8`; `scripts/instalar:41,48,216,223-232`; `README.md:24`.
- `docs/CONVENCOES-APP.md:23,49`; `docs/01-visao-e-escopo.md:19,81-82,104,175-183`; `docs/03-arquitetura-e-stack.md:6,22,49,76,84`; `docs/README.md:16` (entra a ADR-008); `docs/adr/ADR-005` e `ADR-007:8,18`. `docs/02-requisitos.md:89` é da extensão e fica.

### `tests/`

- **Saem inteiros:** `fake_claude.py` (494), `test_claude_run.py` (751), `test_claude_adaptador.py` (675), `test_porta_claude.py` (611), `test_chat_completo_4_checkpoint.py` (406), `test_gasto_claude.py` (376), `test_modelos_claude.py` (376).
- **Saem em parte:** `test_contas_claude.py` (ficam os de provedor ausente, topo sem chave e legado), `test_skills_claude.py` (ficam os do menu do Cursor), `test_mcp_claude.py` (ficam os de MCP e Trazer, reescritos para espaço Cursor; sai o catálogo).
- **Antes de apagar:** `test_chat_completo_1.py:15` importa `_machine`, `_space`, `_up` de `test_porta_claude`; `test_skills_claude.py:15` importa `_Setup` de `test_claude_run`. Os helpers usados passam para o teste que fica.
- **Ajustes:** `test_aplicativo.py:185,474` (dependências); `test_instalar.py:350-390`; `test_chat_completo_1.py:126,152,233-236`; `test_chat_completo_2_summarize.py:26,334-345`; `test_chat_completo_2_editar.py:241-243`; `test_chat_completo_2_front.py:516-525`; `test_chat_completo_4_reanexar.py:33,443-444`; `test_chat_completo_eficiencia.py:331-340`; `test_extensao_regressao.py:85-169` (o caso «Claude por chave» vira «legado não abre»); `test_extensao_janela.py:436,461-465,504-505,665`; `test_extensao_conta.py:243-490`; `fake_ports.py:4-15,68-83` (`rewind`); `fake_sdk.py:867` (`fork`, `checkpoint`); `test_fake_sdk_chat_completo.py:335-476` (testes do fake Claude).

## A decidir

| Item                                                                                            | Motivo                                                                                                         | Proposta                                                     |
| ----------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| `claude-spend.json` e a limpeza em Apagar conta                                                 | Sem `claude_spend.py`, apagar a conta legada deixa a entrada dela no arquivo. O arquivo não tem segredo        | Tirar o módulo e deixar o arquivo                            |
| `adminKey` de conta legada                                                                      | É credencial da organização inteira, parada no disco; «Retirar» some junto com Detalhes                        | Manter (o app não apaga) e Contas avisar que Apagar a remove |
| `modelsLabel`                                                                                   | Fica sempre vazio; é campo do documento (`chat.py:1081`, `extension.js:94`, spec «Payload só com o que mudou») | Remover, com o delta da spec                                 |
| `CLAUDE_AGENT_PREFIX` e `agent_is_of`                                                           | Espaço descontinuado não sobe runtime, então não há conversa `claude-` chegando à porta do Cursor              | Remover e reescrever «Conversa de outro provedor»            |
| `ExitPlanMode` em `chat.py:1301,1308`                                                           | Nome de ferramenta do Claude; o Cursor usa `createPlan`. Inofensivo                                            | Remover, se o teste do plano do Cursor não depender          |
| `.claude-plugin/plugin.json` (`plugins.py:28`) e `${CLAUDE_PLUGIN_ROOT}` (`mcp_servers.py:105`) | Formato de plugin que o Cursor também instala                                                                  | Ficam                                                        |
| Plugins em `espacos/<id>/plugins/claude/`                                                       | Só existem em espaço descontinuado; podem ser trazidos para um Cursor                                          | Ficam no disco; a cópia continua genérica                    |

## Risks / Trade-offs

- **Chave da Anthropic lida como Cursor** se a decisão 7 for esquecida → teste com conta legada que falha se qualquer pedido levar a chave.
- **Ordem com a `chat-completo`.** Ela não está arquivada e os deltas dela em `openspec/changes/chat-completo/specs/` ainda trazem os requisitos do Claude e do checkpoint → arquivar a `chat-completo` antes; se esta for arquivada primeiro, o arquivamento dela traz os requisitos de volta.
- **Árvore com trabalho sem commit** (fase 4 da `chat-completo`, com o checkpoint) → commitar antes do apply, para a remoção ter um diff legível.
- **Cortar teste junto com código** pode esconder regressão do Cursor → os testes mistos são ajustados, não apagados, e os helpers mudam de arquivo antes.
- **Outras changes abertas** (`skills-na-run`, `chat-cursor-runs-ecra-e-velocidade`, `revisao-e-melhorias`) citam Claude e não são editadas aqui → conferir quando forem retomadas.

## Migration Plan

Nenhuma conversão de dado. Quem tem espaço `claude` cria um `claude-extension` e, se quiser, apaga o antigo. `model.json` com a chave `claude` e `skills.json` com `cursorRules` são ignorados. Para voltar atrás, reverter o commit e reinstalar: o disco não mudou.
