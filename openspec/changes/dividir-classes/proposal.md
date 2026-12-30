# dividir-classes

## Por quê

Duas classes concentram o que muda com mais frequência: `Runs` (1.946 linhas, 96 métodos) e `EditorSettings` (1.446 linhas, 73 métodos). Mexer numa aba obriga a entender todas.

## O que muda

- `EditorSettings` vira uma classe por aba. Ela só monta o documento e entrega cada ação.
- `Runs` é dividida depois, do mesmo jeito.

Nenhum comportamento muda.

## Fora desta change

- As telas em HTML: etapa 5.
