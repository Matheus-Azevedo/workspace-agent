# Code spec

## Caminhos lidos

- `src/workspace_agent/editor_settings.py`: `_space_document`, `apply`, `_EXTENSION_REFUSED`, `_pending`, `background`
- `src/workspace_agent/extension_account.py`: `config_dir_of`
- `src/workspace_agent/http.py`: `apply_settings`, `settings_document`
- `editor-extension/configuracoes.html`: `repositorios()`, `mcp()`, `skills()`
- `editor-extension/extension.js`: `onDidReceiveMessage` de configurações

## Testes por cenário (`tests/test_configuracoes_claude.py`)

| Cenário           | Teste                                        |
| ----------------- | -------------------------------------------- |
| Aba MCP com aviso | `test_lista_sem_segredo`                     |
| Comandos vazios   | existente em `tests/test_extensao_janela.py` |
| Token por stdin   | `test_segredo_vai_por_stdin`                 |
| Editar que falha  | `test_editar_restaura`                       |
| Nome com caminho  | `test_skill_com_caminho_recusada`            |
| Sair              | `test_logout_por_host`                       |
