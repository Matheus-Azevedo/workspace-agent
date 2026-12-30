# Desenho

## Testes fora desta máquina

`tests/test_revisao.py` lia o fork compilado ao ser importado, e o arquivo inteiro caía sem ele. A leitura passa a acontecer dentro do teste e pula quando `../code-oss/out` não existe. O teste do guia que executa JavaScript pula sem `node`. No CI há `node`; o fork não é compilado lá, porque leva dezenas de minutos e não é deste repositório.

## CI

- Um arquivo por repositório, `.github/workflows/verificar.yml`, com `permissions: contents: read` e nenhum segredo.
- Ações fixadas pelo commit, com a versão ao lado: uma etiqueta pode mudar de dono, um commit não.
- Python nas duas pontas do que o `pyproject.toml` aceita e a máquina usa: 3.11 e 3.12.
- `npm ci --ignore-scripts`: o CI não precisa do Husky.

## As duas falhas antigas

Eram testes atrasados em relação ao produto, não defeitos. `test_12_5` procurava rótulos que a página Celular trocou, e o de extensões exigia textos de exemplo do desenho antigo.

## Decidido

- **Ditado: fica como está** (30/12/2026). `src/workspace_agent/space/speech.py` usa a chave de fala que vem no Chromium, feita para o Chromium. Se ela parar de funcionar, procura-se outra saída: uma chave da própria pessoa, ou transcrever no computador. O README já diz que o áudio vai para o Google.
- **Histórico do git: repositórios novos** (30/12/2026). Reescrever com envio forçado não bastava: o GitHub guarda à parte os commits dos pull requests. Os dois repositórios foram recriados com o histórico limpo e os antigos ficaram privados. Os números de issue e de pull request citados em documentos anteriores a essa data são dos repositórios antigos.
