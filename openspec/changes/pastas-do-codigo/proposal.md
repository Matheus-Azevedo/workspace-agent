# pastas-do-codigo

## Por quê

Os 45 arquivos de `src/workspace_agent/` estavam todos no mesmo nível. Quem chega não sabe por onde começar, e nada impedia qualquer arquivo de importar qualquer outro.

## O que muda

- 41 arquivos vão para nove pastas por assunto. Quatro ficam na raiz: `__init__.py` e as três entradas.
- Um teste confere quais pastas podem importar quais.

Nenhum comportamento muda. Os comandos `python -m workspace_agent` e `python -m workspace_agent.guia` continuam.

## Fora desta change

- Dividir classes e arquivos grandes: etapa 4.
