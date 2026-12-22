# ADR-007 — Extensão do Claude num espaço próprio

**Estado:** aceito  
**Data:** 2026-12-19

Desde 2026-12-22 o provedor `claude` está descontinuado ([ADR-008](ADR-008-descontinuar-provedor-claude.md)): o que este ADR diz do ADR-005 e das contas com chave da Anthropic é histórico.

## Contexto

O [ADR-005](ADR-005-claude-agent-sdk.md) trouxe o Claude pela chave da API e recusou a extensão Claude Code. A pessoa quer também o chat da extensão `Anthropic.claude-code`, com o login do plano dela, dentro do Code-OSS. O app não pode oferecer login do claude.ai nem guardar essa credencial. A RNF-003 diz que o processo não lê a conversa já aberta no editor, mas o celular precisa listar essas conversas.

## Decisão

1. **Espaço com extensão.** A extensão entra num tipo de espaço próprio (`claude-extension`, [ADR-006](ADR-006-espacos.md)). O chat desse espaço é a extensão, numa aba do editor travada na metade direita da janela. Os outros espaços não mudam.
2. **Instalação e versão.** O app instala a extensão do Open VSX, no pacote da plataforma, e a mantém sempre na última versão estável. A atualização é feita pelo app, sem pré-lançamento.
3. **Conta é uma pasta.** Cada conta de extensão é uma pasta de configuração (`~/.claude` ou `contas-claude/<id>/`) passada à janela por `CLAUDE_CONFIG_DIR`.
4. **Sem credencial no app.** O app não faz login, não lê `.credentials.json`, não guarda nem repassa credencial da Anthropic. O login é na extensão.
5. **Sessões só leitura.** O runtime lê, sem escrever, os `*.jsonl` de sessão da pasta da conta do espaço, só do diretório do espaço. O fio do celular leva só texto, pensamento e nome e estado da ferramenta, com limpeza de segredo. Entrada e saída de ferramenta não entram. No celular o espaço é só leitura (`409`).
6. **Exceção ao ADR-006 item 8 (app do celular).** O app em `../cloud-agent` ignora o corpo do `409` e mostra texto próprio por rota; num espaço com extensão isso engana (por exemplo «Já existe uma run.»). Por isso o app muda, numa change própria dele, feita depois desta: mostra o corpo do `409` e desabilita o envio quando a conversa for de um espaço com extensão. Esta change entrega só o lado do runtime: o `409` com a frase «somente leitura» no corpo. Até a change do app sair, o celular mostra os textos antigos.
7. **Emendas.** Este ADR emenda o item 1 do ADR-005 («nunca pela extensão») e a RNF-003 («não lê a conversa do editor»), só para o espaço com extensão. Os demais itens do ADR-005 e dos espaços com chave continuam.

## Consequências

- O formato das sessões não é documentado e muda com a extensão: o leitor é tolerante e mostra «formato não reconhecido» quando não entende (ver `openspec/changes/archive/2026-12-19-claude-extensao/alteracoes.md`).
- A versão da extensão aparece nos Logs do espaço.
- O espaço com extensão não usa `ClaudePort`, `Runs`, gasto estimado nem chave Admin.
- Travar a aba na metade direita pode exigir mudança no clone do Code-OSS, a medir no spike 1.2.
- O app do celular precisa de uma change própria (exceção do item 6); até lá mostra textos próprios no `409` (task 1.3).

## Teste manual

- Workspace Trust fica no comportamento padrão: a janela mostra o banner de Restricted Mode e a pessoa confia na pasta com «Trust». O app não grava confiança. A extensão não ativa em Restricted Mode, então a primeira janela de cada pasta nova fica sem o Claude até a pessoa confiar (ver `openspec/changes/archive/2026-12-19-claude-extensao/alteracoes.md`).

## Referências

- [ADR-005](ADR-005-claude-agent-sdk.md), [ADR-006](ADR-006-espacos.md), [ADR-008](ADR-008-descontinuar-provedor-claude.md)
- [02 — requisitos](../02-requisitos.md) (RNF-003)
- `openspec/changes/archive/2026-12-19-claude-extensao/`
