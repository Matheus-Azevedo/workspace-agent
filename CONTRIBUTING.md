# Contribuir

Obrigado pelo interesse. Para uma correção pequena, abra um pull request. Para algo que muda o comportamento, abra antes uma issue contando o problema: o projeto escreve a mudança antes do código.

## Preparar

Instale como diz o [README](README.md). Para mexer só no Python e nas telas, o editor compilado não é necessário:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest
npm ci
npm run lint
npx prettier --check .
```

Sem o editor em `../code-oss`, os testes que o leem são pulados. As mesmas verificações rodam no GitHub a cada pull request.

## Regras

- Mudança em código vem com teste. O teste não usa rede nem conta de verdade.
- Commits em português, no formato [Conventional Commits](https://www.conventionalcommits.org/pt-br/), por exemplo `fix(celular): aceita o segredo com espaço no fim`.
- Identificadores em inglês; documentos e textos da tela em português.
- Nenhuma chave, segredo, caminho pessoal ou nome de projeto real em exemplo, teste ou imagem.
- Biblioteca nova só com o motivo no pull request.

## Onde está cada coisa

| Pasta               | O que tem                                                                        |
| ------------------- | -------------------------------------------------------------------------------- |
| `src/`              | Guia e runtime, em Python                                                        |
| `editor/`           | As mudanças sobre o VS Code oficial ([como atualizar](docs/ATUALIZAR-EDITOR.md)) |
| `editor-extension/` | As telas e a extensão que as mostra no editor                                    |
| `scripts/`          | Instalação e abertura                                                            |
| `docs/`             | Requisitos, arquitetura, convenções e decisões (ADR)                             |
| `openspec/`         | Specs em vigor e mudanças em curso                                               |

Quem usa um agente de IA para contribuir encontra as instruções dele em [AGENTS.md](AGENTS.md).
