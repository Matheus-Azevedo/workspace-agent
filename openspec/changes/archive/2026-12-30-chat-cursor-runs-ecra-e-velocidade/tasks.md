<!-- github-issue: Matheus-Azevedo/workspace-agent#23 -->

## 1. Ambiente de sessão MCP

- [x] 1.1 Extrair merge de sessão (`DISPLAY`, `WAYLAND_DISPLAY`, `XAUTHORITY`, `XDG_RUNTIME_DIR`, `DBUS_SESSION_BUS_ADDRESS`, `PATH`) e usá-lo em `run_config` e `probe_stdio` (`src/workspace_agent/mcp_servers.py`)
- [x] 1.2 Teste sem rede: stdio sem env próprio inclui a sessão; env com `DISPLAY` próprio ganha e não apaga `WAYLAND_DISPLAY`

## 2. Várias runs e cliente por agente

- [x] 2.1 Remover 409 de «Já existe uma run.» em `Runs.create` e no fallback de `_steer` (`src/workspace_agent/runs.py`)
- [x] 2.2 `SdkPort`: operações de um agente usam o cliente do slot desse agente (`src/workspace_agent/sdk_run.py`)
- [x] 2.3 Slash / «Trabalhando» / Parar ligados à conversa em foco (`editor-extension/chat.html`)
- [x] 2.4 Actualizar specs principais `run` e `chat-do-editor`; teste da segunda run exige 201 e dois agentes

## 3. Chip slash e links

- [x] 3.1 CSS do chip e dos links em `editor-extension/chat.html` (Dark, Light, padrão)
- [x] 3.2 Espelhar em `docs/design/editor.html`
- [x] 3.3 Actualizar teste do marcador de comando (deixar de descrever como link)

## 4. Velocidade

- [x] 4.1 Medir Cursor vs cópia (envio→Trabalhando, primeiro texto, fim; bridge reutilizada) — checklist manual na entrega
- [x] 4.2 Cortar atraso deste app (bridge viva do slot, MCP com ecrã, cliente certo, delta ao vivo); não inventar atalho

## 5. Docs, issues, review

- [x] 5.1 Actualizar docs do que o código passou a fazer
- [x] 5.2 Sincronizar issue; push só de docs/openspec se aplicável; review
- [x] 5.3 Parar antes do pytest; listar o que medir e clicar
