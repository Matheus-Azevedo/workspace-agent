## Context

Nesta máquina (14/12/2026), a janela e a bridge tinham `DISPLAY=:0`, `WAYLAND_DISPLAY=wayland-0` e `XAUTHORITY`, mas os filhos `chrome-devtools-mcp` da run tinham esses nomes vazios e falhavam com «Missing X server». `run_config()` manda só o `env` gravado; o servidor em `~/.cursor/mcp.json` / `mcp.json` da cópia não traz bloco `env`. `probe_stdio` faz `{**os.environ, **env}`, por isso a aba MCP pode dizer Conectado enquanto a run não abre o ecrã.

`Runs.create` e o fallback de `_steer` respondem 409 quando `board.any_running()`. O Cursor aceita várias runs. `SdkPort` guarda `_current` por última pasta/conta; com duas runs isso troca o cliente no meio.

O chat marca `/comando` com `.slash-cmd` na bolha, mas o CSS usa a cor de link. No Cursor o slash é chip amarelo (`.mention` / `cursor_command`); links usam `textLink` sem sublinhado em repouso.

## Goals / Non-Goals

**Goals:**

- Mesclar ambiente de sessão na config stdio da run e no probe, sem gravar em `mcp.json` nem logar.
- Várias runs em paralelo; steer na mesma conversa; Parar só a foco; cliente por agente.
- Chip slash e links iguais ao Cursor Dark/Light e ao tema padrão desta cópia.
- Medir e cortar atraso deste app (bridge viva, MCP com ecrã, cliente certo, primeiro texto ao chegar).

**Non-Goals:** teto inventado de runs; mudar Auto/conta; commit de `src/`/`tests/` antes de `prosseguir`; pytest antes de `testar`.

## Decisions

1. **Env de sessão no merge, não no ficheiro.** Função única monta `{DISPLAY, WAYLAND_DISPLAY, XAUTHORITY, XDG_RUNTIME_DIR, DBUS_SESSION_BUS_ADDRESS, PATH}` a partir de `os.environ` (só nomes presentes). `run_config` parte desse mapa e aplica o `env` do servidor por cima. `probe_stdio` usa o mesmo merge efetivo. Alternativa rejeitada: gravar no `mcp.json` (vaza sessão e quebra headless).

2. **Tirar o 409 de «já existe run».** `create` deixa de checar `any_running`. Steer continua na conversa `running`. Se a conta/SDK recusar a segunda, a tela mostra a recusa real.

3. **Cliente por slot do agente.** Cada `agent_id` guarda o slot `(account, cwd)`. `open`/`resume`/`send`/`steer`/`pull`/`cancel` usam o cliente desse slot, não um `_current` global. Alternativa rejeitada: serializar todas as runs (volta ao sintoma).

4. **UI como o Cursor medido.** Comando: fundo amarelo secundário, texto amarelo primário, `border-radius: 6px`, `padding: 1px 4px`, `cursor: pointer`. Links: `textLink` Dark `#8FBFFF` / Light `#085AB2`, sem underline em repouso, underline + active no hover. Aplicar em `chat.html` e `docs/design/editor.html`.

5. **Velocidade.** Medir antes/depois. Reaproveitar bridge viva do mesmo slot; MCP com ecrã evita falha/retry; não reiniciar MCP que ainda responde se o código já tiver esse caminho; entregar delta assim que chegar. Sem atalho que pule regra.

## Risks / Trade-offs

- Duas bridges ou dois MCPs pesados ao mesmo tempo → mais CPU; aceitável como no Cursor.
- Conta Cursor pode limitar concorrência → a UI mostra o erro do SDK, sem teto falso.
- Merge de `PATH` da sessão pode diferir do PATH do shell do utilizador → alinhado ao processo da janela, que é o que o ecrã precisa.

## Migration Plan

Nada a migrar em disco. Specs principais e testes da «uma run» atualizam nesta change. `claude-na-run` fica aberta; a regra de uma run por vez deixa de valer.

## Open Questions

- Números exactos Cursor vs cópia só saem da medição manual pós-apply (mesmo prompt, pasta, conta, Auto).
