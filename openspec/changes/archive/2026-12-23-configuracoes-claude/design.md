## Decisions

- **D1. Leitura direta, escrita pelo CLI.** A lista lê `.claude.json`, `.mcp.json`, `settings.json` e `plugins/installed_plugins.json`, e só tira nome, tipo, alcance e alvo (nome do programa ou host). MCP e plugins mudam só por `claude mcp` e `claude plugin`, o binário da extensão instalada no espaço.
- **D2. Conta.** `.claude.json` fica em `~/.claude.json` na conta padrão e em `<pasta>/.claude.json` nas outras. Na conta padrão o CLI roda sem `CLAUDE_CONFIG_DIR`.
- **D3. Segredo por stdin.** `claude mcp add-json <nome> -`, para o token não aparecer na lista de processos.
- **D4. Editar** remove e adiciona; se adicionar falhar, a entrada anterior volta. Campo de segredo vazio mantém o anterior só se o alvo não mudou.
- **D5. Login interativo** (MCP, `gh`, `glab`) abre um terminal da janela com o comando pronto.
- **D6. Skills** não têm comando no CLI: o app grava `SKILL.md`. Link simbólico, skill sincronizada e de plugin são só leitura.
- **D7. `gh`/`glab`** vêm de `auth status` (sem `--show-token`), lidos em segundo plano.

## Risks

- O formato dos arquivos do Claude Code não é contrato público: entrada inesperada é ignorada.
