# Arquitetura e stack

**Data:** 2026-12-01  
**Estado:** aceite para o primeiro corte  
**Decisões:** [ADR-001](adr/ADR-001-processo-python-sdk.md), [ADR-002](adr/ADR-002-rede-e-segredo.md), [ADR-003](adr/ADR-003-tunel-de-saida.md)

## Peças

```text
cloud-agent (app Android)
        │
        ├── em casa ─────────► endereço da página Celular
        └── fora de casa ────► endereço da página Túnel
                                    │
                                    ▼
workspace-agent (este processo)
        │
        ├── cursor-sdk, runtime local, cwd da pasta
        ├── bridge em 127.0.0.1
        ├── túnel de saída, ligado na janela
        └── janela em 127.0.0.1, sem barra de endereço: Pastas, Chave, Celular e Túnel
```

O app não importa este código. A janela configura pastas, chave, segredo e túnel. Ela não desenha a run.

## Camadas

| Camada         | Responsabilidade                                                                                                                                                                            |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Domínio        | Pasta, agente, run, evento. Sem SDK e sem socket                                                                                                                                            |
| Aplicação      | Um caso de uso por ação: listar pastas, cadastrar, retirar, gravar chave, apagar chave, mostrar segredo, gerar segredo, ligar túnel, desligar túnel, criar, acompanhar, continuar, cancelar |
| Adaptador SDK  | `cursor-sdk` com `local` e `cwd`. Sobe e derruba a bridge                                                                                                                                   |
| Adaptador HTTP | Atende o app. Confere o segredo. Não repassa a chave da plataforma                                                                                                                          |

## Stack

| Camada    | Escolha                                              |
| --------- | ---------------------------------------------------- |
| Linguagem | Python. Pacote `workspace_agent`                     |
| SDK       | `cursor-sdk`, runtime local                          |
| Teste     | pytest, SDK falso, sem rede e sem chave              |
| Código    | `src/workspace_agent/` e `tests/`. Ainda não existem |

A change `fundacao` grava as versões e cria `src/`. Ela não espera a `fundacao` de `cloud-agent`.
