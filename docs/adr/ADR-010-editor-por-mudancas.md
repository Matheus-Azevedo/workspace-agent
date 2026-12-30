# ADR-010 — Editor por mudanças sobre o VS Code

**Estado:** aceito  
**Data:** 2026-12-30

## Contexto

O visual da janela exige mudar o workbench, o que uma extensão não alcança. As mudanças viviam num fork inteiro do VS Code: um terceiro repositório, com milhões de linhas da Microsoft para guardar menos de mil nossas.

## Decisão

1. As mudanças ficam neste repositório, em `editor/`. O projeto passa a ter dois repositórios: `workspace-agent` e `cloud-agent`.
2. `editor/VERSAO` traz a versão estável e o commit dela. O instalador baixa do repositório oficial e recusa um commit diferente.
3. Arquivo todo nosso fica em `editor/novos/`. Alteração em arquivo da Microsoft fica em `editor/mudancas/`, por assunto.
4. O editor é montado em `.editor/`, fora do git. É uma pasta gerada; trabalho nela volta para cá com `scripts/editor gerar`.

## Alternativas

- **Manter o fork.** Funciona, mas é mais um repositório para manter, e quem chega não vê o que mudou.
- **Só extensão, no VS Code comum.** Seria o mais simples de manter, mas perde a faixa, as metades e o Início como são.

## Consequências

- Atualizar é trocar a versão e reaplicar ([rotina](../ATUALIZAR-EDITOR.md)).
- Uma mudança no editor aparece no mesmo commit que a mudança no runtime que precisa dela.
- Quem instala ainda baixa e compila o VS Code, até existir um editor empacotado para baixar.
