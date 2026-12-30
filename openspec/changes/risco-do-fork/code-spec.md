# Code spec

| Arquivo                                                | Mudança                                                  |
| ------------------------------------------------------ | -------------------------------------------------------- |
| `src/workspace_agent/window.py`                        | `sandbox_works` e o parâmetro `sandbox` de `open_window` |
| `src/workspace_agent/installer.py`, `scripts/instalar` | passo `sandbox`                                          |
| `../code-oss/.../titlebar/windowTitle.ts`              | sai a constante sem uso                                  |
| `docs/ATUALIZAR-EDITOR.md`                             | rotina de atualização                                    |

| Cenário                               | Teste em `tests/test_instalar.py`                              |
| ------------------------------------- | -------------------------------------------------------------- |
| Sandbox disponível e bloqueada        | `test_sandbox_only_turned_off_when_electron_cannot_use_it`     |
| Perfil pelo instalador                | `test_sandbox_step_asks_only_when_the_system_restricts`        |
| Primeira instalação                   | `test_editor_comes_from_the_official_version_with_our_changes` |
| Mudanças novas                        | `test_editor_is_rebuilt_when_our_changes_change`               |
| Trabalho não guardado                 | `test_editor_with_unsaved_work_is_not_touched`                 |
| Editor antigo até o novo ficar pronto | `test_old_editor_is_used_until_the_new_one_is_ready`           |
