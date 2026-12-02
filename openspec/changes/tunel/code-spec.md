# Code spec — `tunel`

Rastreio: RF-008, RNF-002, RNF-004 / tasks `1.1` a `4.2`

## 1. Código atual (lido)

- `src/workspace_agent/domain.py` — processo, catálogo e portão da chave. Não abre socket e não guarda segredo nem endereço de fora.
- `src/workspace_agent/phone.py` — caso de uso do segredo. `accepts` compara o valor atual. O domínio não recebe esse valor.
- `src/workspace_agent/http.py` — janela em `127.0.0.1` com porta efêmera. `GET /tunel` cai no 404. A aba já aponta para `/tunel`. A escuta da casa responde 401 ou 204 e o log guarda método, caminho e status.
- `src/workspace_agent/__main__.py` — `start` sobe a janela e a escuta da casa. `stop` fecha as duas. Não há túnel.
- `src/workspace_agent/window.py` — abre Chrome ou Edge com `--app`. Não entra nesta change.
- `tests/test_processo.py` — a raiz contém a palavra `túnel` e recusa `segredo`. `stop` fecha a porta da janela.
- `tests/test_celular.py` — a casa recusa pedido sem o segredo e aceita o atual com 204. O bind `192.0.2.1:9` deixa a casa desligada.
- `pyproject.toml` — pacote em `src/`, pytest, sem dependência de execução.
- `docs/design/tunel.html` — desligado, ligando, ligado, caiu e o diálogo de desligar.
- `docs/adr/ADR-003-tunel-de-saida.md` — o ponto 8 ainda diz que a ferramenta entra na fundação. A fundação não a escolheu.

## 2. ANTES / DEPOIS

**ANTES (`src/workspace_agent/domain.py`):** o domínio não conhece o túnel.

**DEPOIS:** o arquivo permanece sem endereço, sem socket e sem segredo. O caso de uso novo não entrega a URL ao domínio.

**ANTES (`src/workspace_agent/http.py`):** `GET /tunel` responde 404.

**DEPOIS:** `GET /tunel` desenha a página em loopback. `POST /tunel/ligar` abre a ligação para a porta da casa. `GET /tunel?acao=desligar` abre o diálogo. `POST /tunel/desligar` fecha. A escuta da casa não muda.

**ANTES (`src/workspace_agent/__main__.py`):** `stop` só fecha as duas escutas.

**DEPOIS:** `start` guarda o caso de uso do túnel, desligado. `stop` fecha a ligação e as duas escutas. O teste injeta o abridor e não executa o `cloudflared`.

## 3. Arquivos impactados

| Path                                 | Alteração                                                        |
| ------------------------------------ | ---------------------------------------------------------------- |
| `src/workspace_agent/tunnel.py`      | criar — caso de uso, comando do quick tunnel e abridor injetável |
| `src/workspace_agent/http.py`        | editar — página `/tunel`                                         |
| `src/workspace_agent/__main__.py`    | editar — guardar o túnel e fechá-lo ao encerrar                  |
| `tests/test_tunel.py`                | criar — um teste por cenário                                     |
| `docs/adr/ADR-003-tunel-de-saida.md` | editar — nomear o `cloudflared` e a consequência do TLS no meio  |

## 4. Testes

| Task                                              | Setup                          | Ação                       | Esperado                                                                                                                                                              |
| ------------------------------------------------- | ------------------------------ | -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1.1 `test_domain_does_not_receive_tunnel_address` | socket do domínio bloqueado    | ligar com abridor falso    | o domínio não recebe a URL e não abre socket                                                                                                                          |
| 2.1 `test_ligar_shows_home_target_and_https_url`  | casa no ar e abridor falso     | `POST /tunel/ligar`        | o abridor recebe a porta da casa, o comando aponta para `127.0.0.1` nessa porta, e a página mostra a URL só de leitura, a frase do segredo da página Celular e copiar |
| 2.2 `test_ligar_without_url_drops_address`        | abridor não devolve URL        | `POST /tunel/ligar`        | aviso de que o endereço deixou de valer, sem URL, e o botão de ligar continua                                                                                         |
| 2.2 `test_ligar_without_home_does_not_open`       | casa desligada                 | `POST /tunel/ligar`        | o abridor não é chamado e a página diz que o endereço deixou de valer                                                                                                 |
| 2.2 `test_drop_hides_url_and_keeps_home`          | túnel ligado                   | a ligação cai              | as duas frases da queda, a URL some, e a casa ainda responde 204 ao segredo atual                                                                                     |
| 2.3 `test_home_log_omits_public_url`              | túnel ligado                   | ler o log da casa          | a URL não aparece no log                                                                                                                                              |
| 3.1 `test_get_tunel_starts_off_without_secret`    | processo no ar                 | `GET /tunel`               | 200, oferece ligar, sem URL, diz que o endereço da página Celular continua, sem o segredo e sem campo de chave                                                        |
| 3.1 `test_ligar_button_is_marked_busy_on_submit`  | processo no ar                 | `GET /tunel`               | o documento marca o botão de ligar como ocupado e desabilitado no envio                                                                                               |
| 3.2 `test_desligar_dialog_keeps_url`              | túnel ligado                   | `GET` com ação de desligar | a página pergunta e a URL continua visível                                                                                                                            |
| 3.2 `test_cancel_desligar_keeps_url`              | diálogo aberto                 | cancelar                   | a URL mostrada é a mesma                                                                                                                                              |
| 3.2 `test_confirm_desligar_closes_link_only`      | túnel ligado                   | confirmar desligar         | a ligação fecha, a URL some, e a casa ainda responde 204                                                                                                              |
| 4.1 `test_stop_closes_tunnel_and_both_listeners`  | túnel ligado e as duas escutas | encerrar                   | loopback e a casa deixam de aceitar conexão, e a ligação é fechada                                                                                                    |

## 5. Riscos

- O pytest executar o `cloudflared` ou sair para a rede → o teste injeta o abridor. O comando só é montado, não lançado.
- A URL ou o segredo ir para o log da casa → o teste lê o log depois de ligar.
- A página de Pastas passar a conter `segredo` → `test_root_names_process_without_product_fields` continua valendo. A frase com a palavra `segredo` fica só em `/tunel`.
- A janela ser publicada no túnel → o comando usa a porta da casa, e o teste confere esse alvo.

## 6. TBD

- Nenhum. Os caminhos acima foram lidos nesta sessão.
