# Code spec

| Arquivo                                        | Mudança                                           |
| ---------------------------------------------- | ------------------------------------------------- |
| `src/workspace_agent/space/editor_settings.py` | fica com `document`, `apply` e a ligação das abas |
| `src/workspace_agent/space/settings/`          | contexto, textos e uma classe por aba             |

| Cenário         | Teste                                                                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| Ação de uma aba | `tests/test_configuracoes.py`, `test_chave.py`, `test_plugins.py`, `test_mcp_claude.py`, `test_skills_claude.py`, `test_reinicio_janela.py` |
