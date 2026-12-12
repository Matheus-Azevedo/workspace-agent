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
        ├── túnel de saída, ligado na página local
        └── janela Code-OSS, dados em editor/, junto com este processo
```

O app não importa este código. A janela aberta é o Code-OSS. Ela tem duas metades da mesma largura: a da esquerda troca o painel e a do chat fica. Em Arquivos, a listagem recolhe e volta por um ícone na barra do editor. Configurações é o último ícone dessa faixa. O processo continua o runtime: chave, modelo, segredo, túnel, atalho, pastas e a API do celular. `GET /` não desenha essa tela. Para subir esta cópia, o caminho está no [README](../README.md).

## Camadas

| Camada         | Responsabilidade                                                                                                                                                                                                                            |
| -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Domínio        | Pasta, agente, run, evento. Sem SDK e sem socket                                                                                                                                                                                            |
| Aplicação      | Um caso de uso por ação: listar pastas, cadastrar, retirar, gravar chave, apagar chave, listar modelos, gravar a escolha, mostrar segredo, gerar segredo, ligar túnel, desligar túnel, criar atalho, criar, acompanhar, continuar, cancelar |
| Adaptador SDK  | `cursor-sdk` com `local` e `cwd`. Sobe e derruba a bridge                                                                                                                                                                                   |
| Adaptador HTTP | Atende o app. Confere o segredo. Não repassa a chave da plataforma                                                                                                                                                                          |

## Stack

| Camada    | Escolha                                 |
| --------- | --------------------------------------- |
| Linguagem | Python. Pacote `workspace_agent`        |
| SDK       | `cursor-sdk`, runtime local             |
| Teste     | pytest, SDK falso, sem rede e sem chave |
| Código    | `src/workspace_agent/` e `tests/`       |

`scripts/abrir-janela` sobe o pacote desta cópia com o Python de `.venv`. Fechar a janela encerra o processo.
