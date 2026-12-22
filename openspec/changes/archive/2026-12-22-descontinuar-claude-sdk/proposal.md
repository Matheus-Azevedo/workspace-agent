## Why

O workspace mantém três tipos de espaço: `cursor` (cursor-sdk), `claude` (chat do workspace pelo `claude-agent-sdk`, ADR-005) e `claude-extension` (extensão `Anthropic.claude-code`, ADR-007). A decisão da pessoa é descontinuar o `claude`: o Claude segue pela extensão, com o plano dela. Nenhum espaço desta máquina usa `provider: "claude"` (há `cursor`, `claude-extension` e um sem campo, que vale `cursor`).

Manter o provedor custa uma porta de run inteira, uma dependência com binário próprio (cerca de 300 MB), ramos por provedor no `runs.py`, nas Configurações e no chat, e pontos a confirmar que seguem abertos (fork e checkpoint da `chat-completo`).

Rastreio: RF-004, RF-005, RNF-004.

## What Changes

- **BREAKING** O provedor `claude` deixa de existir como escolha: não se cria conta nem espaço `claude`, e o servidor recusa o pedido.
- Espaço ou conta `claude` já gravados (outras máquinas) aparecem como «descontinuado»: não abrem, não vão ao celular e nada é apagado pelo app.
- Sai o runtime do provedor: `claude_run.py`, chave da API, chave Admin, gasto, lista de modelos da Anthropic, regras do Cursor na run Claude, catálogo de plugins do Claude e a leitura de `.claude/` no menu `/`.
- Sai o Restore checkpoint inteiro (só existia nesse provedor), inclusive o botão desabilitado no Cursor.
- Somem os ramos por provedor no chat (Context Usage oculto, «Editar» oculto, 422 do `edit` e do `summarize`): fica o comportamento do Cursor.
- A dependência `claude-agent-sdk` sai do `pyproject.toml` e do `scripts/instalar`.
- A ADR-008 «Descontinuar o provedor claude» substitui a ADR-005.

## Capabilities

### New Capabilities

_(nenhuma)_

### Modified Capabilities

- `claude-na-run`: removida inteira (os 18 requisitos).
- `espacos`: espaço e conta com o provedor descontinuado.
- `guia`: o celular não vê o espaço descontinuado.
- `run`: um adaptador só (Cursor), sem import do `claude_agent_sdk`.
- `chat-do-editor`: sem os requisitos do espaço Claude e sem checkpoint; o menu `/` passa a ser descrito aqui.
- `configuracoes-do-editor`: sem conta, Detalhes, gasto, chave Admin, catálogo e skills do Claude.
- `chave`: o espaço nasce `cursor` ou `claude-extension`.
- `claude-extensao`: deixa de falar em «Claude com chave de API» como método ao lado.

## Impact

- Código: 5 módulos apagados em `src/workspace_agent/` e cortes em `runs.py`, `editor_settings.py`, `__main__.py`, `lobby.py`, `plugins.py`, `commands.py`, `chat.py`, `domain.py`, `http.py`, `guide.py`, `copy_store.py`, `models.py`, `spaces.py`.
- Front: `chat.html`, `configuracoes.html`, `inicio.html`, `extension.js`, `docs/design/editor.html` e `inicio.html`.
- Instalação: `pyproject.toml`, `scripts/instalar`, `README.md`.
- Testes: os do provedor saem; entram os do legado, da recusa, do import e da extensão intacta.
- Disco: nada é apagado. `espacos/<id>/claude/`, `claude-spend.json`, `conversations.json` e `accounts.json` ficam como estão.
- Ordem: a `chat-completo` (ainda não arquivada) entra antes desta; ver design.

## Non-goals

- Qualquer mudança no espaço `claude-extension`: conta por `configDir`, `CLAUDE_CONFIG_DIR`, instalação da extensão, sessões no celular.
- Converter espaço ou conversa `claude` em `claude-extension` ou `cursor`.
- Apagar dados antigos, ou desinstalar o `claude-agent-sdk` de um `.venv` que já o tem.
- Checkpoint no Cursor (o SDK não oferece).
