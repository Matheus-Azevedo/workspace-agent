# Code spec

| Arquivo                                                                            | Mudança                                                                                               |
| ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------- |
| `src/workspace_agent/machine/updates.py`                                           | o que está instalado, a busca no GitHub e a busca diária                                              |
| `src/workspace_agent/machine/prepare.py`                                           | baixar, conferir e preparar, num processo próprio                                                     |
| `src/workspace_agent/machine/switch.py`                                            | trocar, com volta                                                                                     |
| `src/workspace_agent/machine/first.py`, `scripts/instalar-pronto`                  | a primeira instalação                                                                                 |
| `scripts/instalar`, `src/workspace_agent/desktop/installer.py`                     | os passos e o perfil da sandbox de uma versão instalada                                               |
| `src/workspace_agent/desktop/shortcut.py`, `scripts/abrir-janela`                  | os lançadores passam por `versoes/atual`                                                              |
| `src/workspace_agent/desktop/window.py`                                            | abre o editor pronto quando a cópia o traz                                                            |
| `scripts/empacotar`, `.github/workflows/empacotar-editor.yml`                      | o pacote de uma versão                                                                                |
| `src/workspace_agent/machine/lobby.py`                                             | ações `updates`, `updatesSearch`, `updatesDaily`, `updatesPrepare`, `updatesCancel` e `updatesSwitch` |
| `src/workspace_agent/__main__.py`                                                  | a busca diária corre enquanto o Início está aberto                                                    |
| `src/workspace_agent/network/api_contract.py`, `space/http.py`, `machine/guide.py` | a versão do app do celular                                                                            |
| `editor-extension/telas/inicio/atualizacoes.js`                                    | a página                                                                                              |

| Cenário                             | Teste em `tests/test_atualizacoes.py`                                                                                 |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Versão nova                         | `test_versao_nova_mostra_as_duas_e_as_notas`                                                                          |
| Sem rede                            | `test_sem_rede_nao_diz_em_dia_e_guarda_a_busca_que_deu_certo`                                                         |
| Busca desligada                     | `test_uma_busca_por_dia_e_so_se_estiver_ligada`                                                                       |
| Preparação falha                    | `test_passo_que_falha_nao_deixa_versao_pela_metade` e outros, em `tests/test_preparar_versao.py`                      |
| Run em curso, Espaço aberto         | `test_com_espaco_aberto_o_botao_nao_troca`, `test_nada_troca_com_algo_ainda_aberto`, em `tests/test_trocar_versao.py` |
| Versão nova não abre                | `test_se_a_nova_nao_abre_a_anterior_volta`                                                                            |
| Primeira instalação, Pacote trocado | `tests/test_primeira_instalacao.py`                                                                                   |
| Versão do app                       | `test_a_pagina_mostra_a_versao_do_ultimo_app_a_conectar`                                                              |
