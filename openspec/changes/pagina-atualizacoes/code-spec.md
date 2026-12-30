# Code spec

| Arquivo                                         | Mudança                                                  |
| ----------------------------------------------- | -------------------------------------------------------- |
| `src/workspace_agent/machine/updates.py`        | o que está instalado, a busca no GitHub e a busca diária |
| `src/workspace_agent/machine/lobby.py`          | ações `updates`, `updatesSearch` e `updatesDaily`        |
| `src/workspace_agent/__main__.py`               | a busca diária corre enquanto o Início está aberto       |
| `editor-extension/telas/inicio/atualizacoes.js` | a página                                                 |

| Cenário          | Teste em `tests/test_atualizacoes.py`                         |
| ---------------- | ------------------------------------------------------------- |
| Versão nova      | `test_versao_nova_mostra_as_duas_e_as_notas`                  |
| Sem rede         | `test_sem_rede_nao_diz_em_dia_e_guarda_a_busca_que_deu_certo` |
| Busca desligada  | `test_uma_busca_por_dia_e_so_se_estiver_ligada`               |
| Preparação falha | por fazer (3.3)                                               |
| Run em curso     | por fazer (3.3)                                               |
