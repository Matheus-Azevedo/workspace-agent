## Why

No espaço com extensão do Claude, as abas MCP e plugins e Skills mostram só um aviso, e a aba Repositórios ignora o login do `gh` e do `glab` da máquina. A pessoa não vê nem gerencia o que o agente tem à disposição.

## What Changes

- MCP e plugins: listar o que a conta e os diretórios do espaço têm; adicionar, editar, remover, entrar e sair pelos comandos do próprio Claude Code.
- Skills: listar as da conta, sincronizadas, de plugin e dos repositórios; criar, editar e excluir as da conta e as dos repositórios.
- Repositórios (todo espaço): bloco «Nesta máquina» com os logins de `gh` e `glab`, com Entrar e Sair.

## Capabilities

### Modified Capabilities

- `claude-extensao`: as abas deixam de ser só aviso.

## Impact

`claude_config.py` e `cli_logins.py` novos; `editor_settings.py`, `configuracoes.html`, `extension.js`.

## Non-goals

- Ler `.credentials.json` ou mostrar segredo de MCP.
- Gerenciar conectores do claude.ai (ficam no site).
- Mudar MCP, plugins e skills dos espaços Cursor.
