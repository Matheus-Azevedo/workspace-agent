# Code spec

| Arquivo                                                 | Mudança                                                    |
| ------------------------------------------------------- | ---------------------------------------------------------- |
| `tests/test_revisao.py`                                 | `_compiled(path)` lê o fork dentro do teste e pula sem ele |
| `tests/test_guia.py`                                    | `_extension_asks_to_stop` pula sem `node`                  |
| `tests/test_melhorias.py`                               | `test_12_5` confere o que a página Celular envia           |
| `tests/test_extensoes.py`                               | confere as seções da página, não textos de exemplo         |
| `tests/test_migracao.py`                                | ordem esperada com os nomes fictícios                      |
| `.github/workflows/verificar.yml`                       | testes (3.11 e 3.12) e estilo; também no `cloud-agent`     |
| `README.md`, `SECURITY.md`, `CONTRIBUTING.md`, `NOTICE` | documentos públicos                                        |

| Cenário                  | Conferência                                                |
| ------------------------ | ---------------------------------------------------------- |
| Sem o fork compilado     | suíte num clone limpo, `HOME` vazio e sem `node` no `PATH` |
| Teste quebrado           | `.github/workflows/verificar.yml`                          |
| Exemplo de espaço        | busca pelos nomes antigos em `git ls-files`                |
| Quem nunca viu o projeto | leitura do README                                          |
