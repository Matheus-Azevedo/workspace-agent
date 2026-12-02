# Code spec — `configuracoes-e-logs`

Rastreio: RF-001, RF-009 / tasks `1.1`, `2.1`, `3.1`

## 1. Código atual (lido)

- `src/workspace_agent/http.py` — quatro páginas com abas Pastas, Chave, Celular e Túnel
- `src/workspace_agent/__main__.py` — sobe a janela, a escuta da casa e o túnel
- `src/workspace_agent/tunnel.py` — liga, derruba e instala o cloudflared
- `src/workspace_agent/domain.py` — processo, catálogo e chave, sem log
- `docs/design/base.css` — folha da janela
- `tests/test_processo.py`, `tests/test_pastas.py`, `tests/test_tunel.py` — a raiz e o túnel ainda esperam as quatro abas

## 2. ANTES / DEPOIS

**ANTES (`http.py`):** cada caminho desenha a própria página e a própria aba.
**DEPOIS:** `GET /`, `/chave`, `/celular` e `/tunel` desenham Configurações, na ordem Chave, Celular, Túnel, Área de trabalho e Pastas. `POST /atalho` grava o atalho desta cópia. `GET /logs` desenha o journal.

**ANTES:** a escuta da casa só guarda `método caminho status`.
**DEPOIS:** o mesmo journal recebe a ação concluída e a falha, sem chave, segredo, URL pública nem prompt.

## 3. Arquivos impactados

| Path                                                                                                                              | Alteração                              |
| --------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------- |
| `src/workspace_agent/journal.py`                                                                                                  | criar — notas fora do domínio          |
| `src/workspace_agent/shortcut.py`                                                                                                 | criar — grava o atalho fora do domínio |
| `scripts/abrir-janela`                                                                                                            | criar — abre esta cópia                |
| `tests/test_atalho.py`                                                                                                            | criar — botão da área de trabalho      |
| `src/workspace_agent/http.py`                                                                                                     | editar — uma página e a aba Logs       |
| `src/workspace_agent/__main__.py`                                                                                                 | editar — um journal compartilhado      |
| `src/workspace_agent/tunnel.py`                                                                                                   | editar — a queda grava a linha         |
| `tests/test_logs.py`                                                                                                              | criar — cenários da aba                |
| `tests/test_processo.py`, `tests/test_pastas.py`, `tests/test_tunel.py`                                                           | editar — abas e segredo na seção certa |
| `docs/design/base.css`, `docs/design/configuracoes.html`, `docs/design/logs.html`                                                 | editar — blocos e a lista              |
| `docs/01-visao-e-escopo.md`, `docs/02-requisitos.md`, `docs/03-arquitetura-e-stack.md`, `docs/adr/ADR-001-processo-python-sdk.md` | editar — duas abas                     |

## 4. Testes

| Task | Setup            | Ação           | Esperado                                                                |
| ---- | ---------------- | -------------- | ----------------------------------------------------------------------- |
| 1.1  | processo no ar   | `GET /`        | 200, `workspace-agent`, abas Configurações e Logs, sem prompt           |
| 1.1  | lista vazia      | `GET /`        | tela, `Nenhuma pasta ainda.`, `Escolher pasta`, Pastas por último       |
| 1.1  | atalho na página | `GET /`        | Área de trabalho entre Túnel e Pastas, com Criar atalho                 |
| 1.1  | clique no atalho | `POST /atalho` | `workspace-agent.desktop` com Exec nesta cópia, página confirma         |
| 1.1  | script ausente   | `POST /atalho` | diz que não foi possível e não grava o arquivo                          |
| 1.1  | túnel desligado  | `GET /tunel`   | oferece ligar, sem `https`, segredo só fora da seção Túnel              |
| 2.1  | nada feito       | `GET /logs`    | `Processo no ar.` e `Nada além da subida.`                              |
| 2.1  | pasta cadastrada | `GET /logs`    | a linha da pasta vem antes da subida                                    |
| 2.1  | nome repetido    | `GET /logs`    | `Nada foi gravado.` em `logline err`                                    |
| 2.1  | segredo novo     | `GET /logs`    | diz que gerou e não mostra o valor                                      |
| 2.1  | túnel com URL    | `GET /logs`    | `Túnel ligado.` e a URL ausente                                         |
| 2.1  | run sem chave    | `GET /logs`    | a frase da recusa, `Retorno 409`, sem o prompt                          |
| 2.1  | run com resposta | `GET /logs`    | `Retorno 201`, a resposta e a ferramenta, uma vez, sem prompt nem chave |
| 2.1  | journal grava    | domínio        | o texto não entra no domínio e não abre socket                          |

## 5. Riscos

- A raiz passa a mostrar o segredo na seção Celular → o log continua sem o valor
- Dois `id="endereco"` quebrariam o campo do túnel → o da casa usa `endereco-casa`

## 6. TBD

- nenhum
