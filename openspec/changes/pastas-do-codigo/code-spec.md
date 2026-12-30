# Code spec

| Arquivo                  | Mudança                                                     |
| ------------------------ | ----------------------------------------------------------- |
| `src/workspace_agent/*/` | arquivos movidos; só importações e caminhos relativos mudam |
| `scripts/instalar`       | `workspace_agent.desktop.shortcut`                          |
| `tests/`                 | importações                                                 |

| Cenário                  | Teste                                                                    |
| ------------------------ | ------------------------------------------------------------------------ |
| Importação fora da regra | `tests/test_pastas_do_codigo.py::test_folders_only_import_what_is_below` |
