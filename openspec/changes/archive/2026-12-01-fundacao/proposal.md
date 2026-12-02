## Why

Não existe código em `src/`. Sem o processo no ar e sem a janela dele, as changes de pasta, chave, segredo e túnel não têm onde morar. A fundação do app irmão não precisa esperar esta.

## What Changes

- Criar o pacote `workspace_agent` em `src/workspace_agent/` e os testes em `tests/`.
- O processo sobe e encerra nesta máquina (RF-001).
- Ao subir, a janela abre sem barra de endereço e sem abas, em `127.0.0.1`, no Chrome ou no Edge em modo aplicativo (ADR-001).
- Um teste sobe sem rede, sem chave e sem a bridge do SDK.
- O Husky, o Prettier e o gancho da mensagem já estão na raiz e não entram de novo.

## Capabilities

### New Capabilities

- `processo`: subir e encerrar o processo, e abrir a janela vazia de produto em `127.0.0.1`.

### Modified Capabilities

- Nenhuma. `openspec/specs/` ainda não tem capacidade.

## Impact

- Código novo em `src/workspace_agent/` e `tests/`.
- Dependência de execução: Python e o Chrome ou o Edge já instalados nesta máquina. O Firefox não abre essa janela.
- Sem `cursor-sdk`, sem escuta na rede da casa e sem túnel nesta change.

## Non-goals

- Cadastrar pasta, gravar chave, mostrar segredo e ligar o túnel (RF-002, RF-006, RF-007, RF-008).
- Criar, acompanhar, continuar ou cancelar a run (RF-003, RF-004, RF-005).
- Ler a conversa já aberta no editor ou implementar Remote Control (RNF-003).
- Esperar a fundação de `../cloud-agent`.
