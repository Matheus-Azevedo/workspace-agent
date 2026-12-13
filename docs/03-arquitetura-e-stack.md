# Arquitetura e stack

**Data:** 2026-12-01  
**Estado:** aceite para o primeiro corte  
**Decisões:** [ADR-001](adr/ADR-001-processo-python-sdk.md), [ADR-002](adr/ADR-002-rede-e-segredo.md), [ADR-003](adr/ADR-003-tunel-de-saida.md), [ADR-004](adr/ADR-004-aplicativo-unico.md)

## Peças

```text
cloud-agent (app Android)
        │
        ├── em casa ─────────► endereço da página Celular
        └── fora de casa ────► endereço da página Túnel
                                    │
                                    ▼
workspace-agent (este aplicativo)
        │
        ├── janela Code-OSS e runtime Python no mesmo tempo de vida
        ├── cursor-sdk, runtime local, cwd da pasta
        ├── bridge em 127.0.0.1
        ├── túnel de saída, ligado na página local
        └── dados da janela em editor/
```

O app não importa este código. A janela aberta é o Code-OSS. Ela tem duas metades da mesma largura: a da esquerda troca o painel e a do chat fica. Arquivos e Source Control ocupam essa metade inteira, e abrir um arquivo leva ao Visualizador. Configurações é o último ícone dessa faixa. O runtime continua neste processo: chave, modelo, segredo, túnel, atalho, pastas e a API do celular. `GET /` não desenha essa tela. Para subir esta cópia, o caminho está no [README](../README.md).

O desenho acima é o que o código faz hoje. `aplicativo-unico` já juntou a janela e o runtime. `chat-do-editor` pôs o chat nessa metade: as conversas nascidas neste processo, com `steer` enquanto a run corre, `resume` depois que o processo sobe de novo, e `conversations.json` sem a chave. O ditado e o Voice chat passam por `speech.py` (`POST /editor/transcribe`); o webview do Code-OSS libera `media` e `microphone`. Com a run em curso, `SendOptions.on_delta` empurra texto e pensamento token a token para o fio (e `messages()` não repete o que já veio por delta); `GET /editor/chat?wait=1` segura até o fio mudar (~16 ms), em vez de poll fixo a cada 700 ms. `extensoes-do-editor` pôs a galeria na outra metade: a busca consulta o Open VSX e a cópia fica em `editor/extensions`. O desenho da janela permanece. O celular continua cliente da mesma API. A decisão de um aplicativo está no [ADR-004](adr/ADR-004-aplicativo-unico.md). A worktree do Cursor fica no chat: `worktrees.py` acha os `.git` e o checkout fica fora da pasta principal. A Source Control da faixa é a nativa do Code-OSS. O tema gravado em `editor/User/settings.json` é o que a janela abre. O consumo da conta sai de `usage.py`, lido no serviço do Cursor e mostrado em Detalhes; com os dois bolsos cheios, Auto ainda envia. `revisao-e-melhorias` pôs várias contas de repositório, MCP e plugins na run, as skills ligadas na run e o fio do chat como o Cursor. `skills-na-run` continua a escuta da pergunta no celular. `comandos-do-editor` vem a seguir.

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

`scripts/abrir-janela` abre o aplicativo desta cópia com o Python de `.venv`. A escuta sobe antes da janela. Fechar grava o diretório e encerra a janela e o runtime. Minimizar deixa os dois no ar.
