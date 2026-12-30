# Code spec

| Arquivo                                                | Mudança                                                  |
| ------------------------------------------------------ | -------------------------------------------------------- |
| `src/workspace_agent/window.py`                        | `sandbox_works` e o parâmetro `sandbox` de `open_window` |
| `src/workspace_agent/installer.py`, `scripts/instalar` | passo `sandbox`                                          |
| `../code-oss/.../titlebar/windowTitle.ts`              | sai a constante sem uso                                  |
| `docs/ATUALIZAR-EDITOR.md`                             | rotina de atualização                                    |

| Cenário                        | Teste em `tests/test_instalar.py`                          |
| ------------------------------ | ---------------------------------------------------------- |
| Sandbox disponível e bloqueada | `test_sandbox_only_turned_off_when_electron_cannot_use_it` |
| Perfil pelo instalador         | `test_sandbox_step_asks_only_when_the_system_restricts`    |
