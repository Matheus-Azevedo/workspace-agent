## ADDED Requirements

### Requirement: Probe MCP e run com o mesmo ambiente de sessão

O probe stdio da aba MCP e plugins e a config que a run manda ao SDK SHALL montar o mesmo ambiente de sessão efectivo: variáveis de sessão do processo, com o `env` gravado no servidor a sobrescrever só as chaves que define. A aba SHALL NOT mostrar comando, env nem segredo. O ficheiro `mcp.json` SHALL NOT passar a guardar as variáveis de sessão.

#### Scenario: Probe e run alinhados

- **WHEN** o processo tem `DISPLAY` e `WAYLAND_DISPLAY` e o servidor stdio não define `env`
- **THEN** o probe e a config da run SHALL ambos incluir esses nomes
- **AND** a UI da aba MCP SHALL NOT listar esses valores
