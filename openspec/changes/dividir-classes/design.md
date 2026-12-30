# Desenho

## Configurações

| Módulo em `space/settings/`                                                                         | O que tem                                                                                            |
| --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `context.py`                                                                                        | O que as abas compartilham: raízes, conta, avisos e o que o runtime liga; e o `mcp.json` com a trava |
| `accounts.py`, `repositories.py`, `servers.py`, `plugins.py`, `skills.py`, `themes.py`, `claude.py` | Uma aba cada                                                                                         |
| `texts.py`                                                                                          | Textos e listas fixas                                                                                |

- Os métodos foram movidos sem reescrita; mudaram só o endereço do que usam.
- Cada aba guarda o próprio estado. Plugins depende de servidores, porque instalar um plugin cadastra e confere os servidores dele. As outras não se conhecem.
- O runtime continua ligando as portas em `EditorSettings`, que as repassa ao contexto. Assim `http.py` e `__main__.py` não mudam.
- Nos testes, só mudou o endereço de métodos internos. Nenhuma conferência mudou.

## Runs

A definir antes do código: primeiro o mapa do que cada método lê e grava, porque ali há threads e travas.
