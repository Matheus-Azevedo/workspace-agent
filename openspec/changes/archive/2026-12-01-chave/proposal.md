## Why

A página Pastas já aponta para Chave, e essa rota ainda não existe. Sem a chave da plataforma gravada neste processo, uma run local não pode começar (RF-007). O celular não recebe essa chave (RNF-001, ADR-002).

## What Changes

- A página Chave, em `127.0.0.1`, valida a chave na conta antes de gravar, mostra nome e e-mail quando a conta devolver, e esvazia o campo.
- `401` e `403` não gravam. Sem rede, nada muda. Trocar só substitui depois da nova ser aceita. Apagar tira a chave deste computador.
- A resposta, o log e o teste commitado não contêm a chave. O arquivo dela fica fora do repositório.
- Sem chave gravada, o processo recusa começar uma run local. Esta change não cria a run.

## Capabilities

### New Capabilities

- `chave`: gravar, trocar e apagar a chave da plataforma nesta máquina, depois de confirmar na conta, sem devolvê-la ao celular.

### Modified Capabilities

- Nenhuma. `openspec/specs/processo/` continua a tratar da subida e da janela.

## Impact

- Código em `src/workspace_agent/` e `tests/`. A página `/chave` passa a existir. A escuta continua em `127.0.0.1`.
- A confirmação fala com a conta da plataforma. O teste usa um confirmador falso e não sai da máquina.
- Sem biblioteca nova e sem `cursor-sdk`.

## Non-goals

- Criar, acompanhar, continuar ou cancelar a run (RF-003, RF-004, RF-005).
- Segredo do celular e túnel (RF-006, RF-008).
- Enviar a chave ao app ou pedir `CURSOR_API_KEY` no ambiente (RNF-001).
- Ler a conversa do editor ou implementar Remote Control (RNF-003).
