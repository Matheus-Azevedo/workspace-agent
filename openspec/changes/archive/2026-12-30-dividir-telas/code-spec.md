# Code spec

| Arquivo                         | Mudança                                                            |
| ------------------------------- | ------------------------------------------------------------------ |
| `editor-extension/telas/`       | uma pasta por tela e `comum/`                                      |
| `editor-extension/*.html`       | saem; cada tela vai para a pasta dela                              |
| `editor-extension/extension.js` | uma função monta a página de uma tela e libera só a pasta `telas/` |
| `eslint.config.js`              | lê `telas/**/*.js` como código de navegador                        |
| `tests/telas.py`                | devolve o texto de uma tela com os arquivos dela juntos            |

| Cenário             | Teste                                                      |
| ------------------- | ---------------------------------------------------------- |
| Código de fora      | `tests/test_telas.py`: a regra de origem em todas as telas |
| Arquivo sem uso     | `tests/test_telas.py`: todo arquivo é carregado            |
| Mesmo comportamento | os testes de tela que já existem                           |
