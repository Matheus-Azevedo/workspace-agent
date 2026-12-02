# Code spec — `instalar-cloudflared`

Rastreio: RF-008 / tasks `1.1` a `3.1`

## 1. Código atual (lido)

- `src/workspace_agent/tunnel.py` — liga o quick tunnel. `cloudflared_command` começa com o nome `cloudflared`. Não há busca nem instalação.
- `src/workspace_agent/http.py` — `render_tunnel_page` mostra ligar, o endereço, a queda e o diálogo de desligar. `GET /tunel?acao=desligar` pede confirmação. `POST /tunel/ligar` e `POST /tunel/desligar` existem.
- `src/workspace_agent/__main__.py` — cria `Tunnel` com o abridor injetável.
- `src/workspace_agent/domain.py` — processo, pastas, chave e run. Sem caminho de binário.
- `tests/test_tunel.py` — cobre ligar, cair, desligar e o log. `test_get_tunel_starts_off_without_secret` lê a página desligada.
- `docs/adr/ADR-003-tunel-de-saida.md` — o ponto 8 diz que o binário já está na máquina.
- `docs/02-requisitos.md` — o RF-008 manda a ferramenta obedecer ao ADR-003.
- `docs/design/tunel.html` — estados desligado, ligando, ligado, caiu e desligar. Sem verificação.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/tunnel.py`):** o comando usa o nome `cloudflared` e o caso de uso só liga, desliga e observa a queda.
**DEPOIS:** o caso de uso também procura o binário e grava o arquivo oficial quando a pessoa confirma. O comando aceita o caminho encontrado.

**ANTES (`src/workspace_agent/http.py`):** a página desligada só oferece ligar.
**DEPOIS:** desligada e caída também oferecem verificar. Ausente abre o diálogo. Confirmar posta em `/tunel/instalar`.

## 3. Arquivos impactados

| Path                                 | Alteração                                     |
| ------------------------------------ | --------------------------------------------- |
| `src/workspace_agent/tunnel.py`      | editar — busca e instalação injetáveis        |
| `src/workspace_agent/http.py`        | editar — botão, diálogo e rota                |
| `src/workspace_agent/__main__.py`    | editar — aceitar busca e instalação injetadas |
| `tests/test_tunel.py`                | editar — cenários novos                       |
| `docs/adr/ADR-003-tunel-de-saida.md` | editar — instalação confirmada                |
| `docs/02-requisitos.md`              | editar — RF-008                               |
| `docs/design/tunel.html`             | editar — botão e diálogo                      |

## 4. Testes

| Task                                           | Setup                                 | Ação                        | Esperado                                                                  |
| ---------------------------------------------- | ------------------------------------- | --------------------------- | ------------------------------------------------------------------------- |
| 1.1 `test_check_finds_cloudflared_on_path`     | busca devolve um caminho              | `GET /tunel?acao=verificar` | 200 e a frase de instalado, sem o segredo                                 |
| 1.1 `test_check_missing_asks_before_download`  | busca devolve nada                    | verificar                   | pergunta, download não chamado                                            |
| 1.1 `test_check_does_not_touch_domain`         | socket bloqueado                      | caso de uso verifica        | domínio sem o caminho e sem socket                                        |
| 2.1 `test_confirm_install_writes_executable`   | diálogo aberto, `x86_64`, corpo `200` | `POST /tunel/instalar`      | arquivo executável, URL amd64, processo não executado, frase de instalado |
| 2.1 `test_cancel_install_does_not_download`    | diálogo aberto                        | `GET /tunel`                | download não chamado                                                      |
| 2.1 `test_install_failure_leaves_no_binary`    | download falha                        | confirmar                   | destino ausente e frase de falha                                          |
| 2.1 `test_install_unknown_arch_skips_download` | máquina `i686`                        | confirmar                   | download não chamado e frase de falha                                     |

## 5. Riscos

- O pytest baixar o binário → a abertura de URL é injetada. O teste não chama a função real de rede.
- A página desligada deixar de oferecer ligar → o botão novo entra ao lado, e o teste existente de ligar continua.

## 6. TBD

- nenhum
