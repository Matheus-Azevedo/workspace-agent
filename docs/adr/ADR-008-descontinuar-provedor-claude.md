# ADR-008 — Descontinuar o provedor claude

**Estado:** aceito  
**Data:** 2026-12-22

## Contexto

O [ADR-005](ADR-005-claude-agent-sdk.md) pôs o Claude no chat do workspace pelo `claude-agent-sdk`, com a chave da API. O [ADR-007](ADR-007-extensao-claude.md) trouxe depois a extensão `Anthropic.claude-code`, com o login do plano da pessoa. Ficaram dois caminhos para o mesmo modelo. O primeiro custa uma porta de run inteira, uma dependência com binário próprio (cerca de 300 MB), ramos por provedor no runtime, nas Configurações e no chat, e pontos que seguiam a confirmar (fork e checkpoint). Nenhum espaço desta máquina usa `provider: "claude"`.

## Decisão

1. O provedor `claude` é descontinuado. Ficam `cursor` (`cursor-sdk`) e `claude-extension` (a extensão, ADR-007). A conta e o espaço novos só nascem com um dos dois.
2. O `claude-agent-sdk` sai do projeto, e nenhum caminho do processo o importa. Isso desfaz a exceção que o ADR-005 abriu no item 1 do ADR-001 e no item 4 do ADR-004: volta a não entrar outro SDK.
3. `claude` continua reconhecido como provedor descontinuado (`RETIRED_PROVIDERS`). Ele nunca é lido como `cursor`: a chave da Anthropic gravada iria para `api.cursor.com`. Quem dá chave a `api.cursor.com` continua com guarda positiva (`cursor`).
4. Nada é apagado pelo app. Espaço e conta já gravados aparecem como descontinuados, não abrem e não vão ao celular. `espaco.json`, as conversas, `espacos/<id>/claude/`, `accounts.json`, `claude-spend.json` e os plugins em `plugins/claude/` ficam no disco até a pessoa apagar o espaço ou a conta.
5. O Restore checkpoint sai inteiro: só existia nesse provedor.
6. Não há migração de espaço ou de conversa `claude` para `claude-extension` nem para `cursor`.

## Consequências

- Saem a chave da API e a chave Admin como métodos, o gasto estimado, o gasto da organização, a lista de modelos da Anthropic, o catálogo de plugins do Claude, as regras do Cursor na run e a leitura de `.claude/` no menu `/`.
- Uma `adminKey` de conta antiga fica parada no disco; Contas avisa que Apagar a remove.
- O ADR-005 deixa de valer. As emendas do ADR-007 ao ADR-005 perdem o objeto; o resto do ADR-007 continua, e o espaço com extensão não muda.
- Um `.venv` antigo pode continuar com o pacote instalado, sem uso.
- Para voltar atrás, reverter o commit e reinstalar: o disco não mudou.

## Referências

- [ADR-005](ADR-005-claude-agent-sdk.md), [ADR-007](ADR-007-extensao-claude.md)
- `openspec/changes/descontinuar-claude-sdk/`
- https://github.com/Matheus-Azevedo/workspace-agent/issues/34
