## Context

`janela-do-editor` deixa na janela a barra de título, a faixa de seis ícones, a metade que troca, o chat e a barra azul. O código do workbench em `Remote-Agent/code-oss` continua com busca, git, terminal, formatação e depurador. Esses recursos não cabem no desenho atual. A pessoa pediu para escondê-los agora e, depois da casca, escolher o que volta e por onde.

## Goals / Non-Goals

**Goals:**

- Abrir os recursos úteis pela lista de comandos, no Ctrl+Shift+P.
- Manter a faixa e as duas metades como `janela-do-editor` as fecha.
- Deixar o depurador alcançável, sem ícone, até haver desenho.

**Non-Goals:**

- Implementar antes de a pessoa pedir.
- Criar painel, ícone ou metade para essa lista.
- Restaurar Copilot, Agents, conta Microsoft, marketplace da Microsoft ou boas-vindas.
- Mover o checkout para fora da barra azul.

## Decisions

1. A porta é a lista de comandos que `janela-do-editor` já põe no centro da barra. Um recurso volta como comando. Tela nova só quando o desenho existir. A faixa não cresce.
2. A lista desta IDE oferece buscar e substituir no arquivo, buscar e substituir na pasta, ir para a definição, ver referências, renomear, ver a diferença, preparar a alteração, gravar a alteração, novo terminal, dividir o editor, formatar o arquivo, atalhos de teclado e depurador. O checkout continua na barra azul.
3. Copilot, Agents, entrar com conta Microsoft, o marketplace da Microsoft e as boas-vindas não entram nessa lista. O código pode continuar no clone. A janela não os oferece.
4. O depurador é o único que pede superfície própria. Até o desenho, ele abre pelo comando e a faixa segue com os seis ícones.

## Risks / Trade-offs

- [O workbench mostra o comando com outro nome] → o code-spec, quando a implementação for pedida, casa cada item desta lista com o comando do workbench.
- [A lista nativa traz centenas de comandos] → esta change define os que a IDE oferece. O restante não vira atalho da faixa.
- [O depurador sem desenho ocupa a metade] → ele abre por cima do que a pessoa chamou e, ao fechar, a metade anterior volta. Não ganha ícone.

## Migration Plan

Nada migra. Rollback é tirar esses comandos da lista. A casca de `janela-do-editor` permanece.

## Open Questions

- O nome de cada comando no workbench fica para o code-spec, quando a implementação for pedida.
