## Why

A fundação sobe o processo e a janela, mas a página ainda não guarda pasta. Sem a lista neste processo, o agente local não tem `cwd` (RF-002). Chave, segredo, túnel e run esperam essa lista.

## What Changes

- A página em `127.0.0.1` passa a listar, escolher, cadastrar e retirar pasta. A tela servida é a de `docs/design/pastas.html`, com o CSS de `docs/design/base.css`.
- Cada item tem nome único e caminho absoluto de um diretório que existe nesta máquina. Nome repetido, nome vazio ou caminho ausente é recusado e a lista não muda.
- Retirar tira o item da lista. O diretório no disco continua.
- A lista fica neste processo e sobrevive a um novo arranque, num arquivo desta máquina, sem chave e sem segredo.
- A página deixa de ser só o aviso de processo no ar. A barra mostra Pastas, Chave, Celular e Túnel, como no desenho. Não há campo de chave da plataforma nem de segredo.

## Capabilities

### New Capabilities

- `pastas`: listar, escolher, cadastrar e retirar pasta nesta máquina.

### Modified Capabilities

- `processo`: a página em `127.0.0.1` passa a oferecer pasta e mostra as abas do desenho. Continua sem campo de chave da plataforma e sem segredo.

## Impact

- Código em `src/workspace_agent/` e testes em `tests/`.
- `GET /` muda de corpo. A escuta continua só em `127.0.0.1`.
- Sem `cursor-sdk`, sem biblioteca nova e sem escuta fora de loopback.
- O app ainda não lê a lista. Isso espera o segredo.

## Non-goals

- Página Chave, Celular ou Túnel (RF-007, RF-006, RF-008).
- Criar, acompanhar, continuar ou cancelar a run (RF-003, RF-004, RF-005).
- O app ler a lista ou abrir agente fora da lista.
- Remote Control e a conversa já aberta no editor (RNF-003).
