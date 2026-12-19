# Instruções do projeto (Remote-Agent Máquina)

Processo Python nesta máquina. Abre uma run nova do SDK oficial na pasta escolhida. O app irmão em `../cloud-agent` fala só com este processo. A conversa já aberta no editor fica de fora. Detalhe em `docs/02-requisitos.md`.

As decisões estão em `docs/CONVENCOES-APP.md` e nos ADR em `docs/adr/`. Este arquivo não as repete.

## Antes de agir

1. Ler `docs/CONVENCOES-APP.md`.
2. Ler os ADR em `docs/adr/` e o documento do assunto em `docs/`.
3. Se o pedido contradizer esses arquivos, parar e perguntar.

## Como trabalhar

- Sem change ativa em `openspec/changes/`, não implementar comportamento de produto.
- Formato da change, `code-spec.md` e issue no GitHub: secção Specs de `docs/CONVENCOES-APP.md`.
- Comandos: `/opsx-propose`, `/opsx-explore`, `/opsx-apply`, `/opsx-update`, `/opsx-sync`, `/opsx-archive`, `/opsx-issues`, `/opsx-code-spec`, `/opsx-review`, `/opsx-fluxo`.
- Uma change completa segue `/opsx-fluxo`. Propose, apply, update e archive já chamam `/opsx-issues`. Não criar issue por outro caminho.
- `testar` roda `pytest`. `prosseguir` commita o código e arquiva. Outra frase não autoriza esses passos.
- O código está em `src/workspace_agent/` e os testes em `tests/`.
- Não investigar, reproduzir nem implementar o pareamento do Remote Control.
- A fundação deste repositório não espera a fundação do app em `../cloud-agent`.
