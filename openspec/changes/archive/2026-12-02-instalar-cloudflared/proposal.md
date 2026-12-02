## Why

Ligar o túnel sem o `cloudflared` no computador cai em «O endereço de fora deixou de valer.» (RF-008). A página não diz que o programa falta e não oferece instalá-lo. O [ADR-003](../../../docs/adr/ADR-003-tunel-de-saida.md) mandava o binário já estar na máquina.

## What Changes

- A página Túnel ganha **Verificar cloudflared**. Se o programa está no `PATH` ou em `~/.local/bin`, a página diz que está instalado.
- Se não está, a página pergunta. **Instalar** baixa o binário oficial do Linux para `~/.local/bin` e não o executa. **Cancelar** não baixa nada.
- O [ADR-003](../../../docs/adr/ADR-003-tunel-de-saida.md) passa a permitir essa instalação confirmada. Continua sem conta e sem credencial.
- O teste não baixa o arquivo e não executa o binário.

## Capabilities

### New Capabilities

- Nenhuma.

### Modified Capabilities

- `tunel`: conferir o `cloudflared` e instalá-lo só depois da confirmação.

## Impact

- Código em `src/workspace_agent/tunnel.py` e `http.py`, testes em `tests/test_tunel.py`, o ADR-003 e o RF-008.
- Sem biblioteca Python nova. O download usa a biblioteca padrão.

## Non-goals

- Criar conta na Cloudflare ou gravar credencial.
- Instalar sem a pessoa confirmar.
- Executar o `cloudflared` no teste ou no passo de instalar.
- Abrir o túnel sozinho depois da instalação.
