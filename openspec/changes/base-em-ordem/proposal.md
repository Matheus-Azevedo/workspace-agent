# base-em-ordem

## Por quê

O projeto vai ser divulgado. Hoje quem chega vê um README que descreve outra fase do produto, não tem como saber se os testes passam e encontra nomes de projetos de trabalho nos exemplos. Dois testes falhavam havia semanas sem ninguém notar, porque nada os roda fora desta máquina.

É a primeira de cinco etapas para o projeto crescer sem se perder: base em ordem, risco do fork, pastas por assunto, classes grandes, telas grandes. Cada etapa é uma change e nenhuma muda o comportamento do produto.

## O que muda

- Os testes passam num clone limpo, sem o fork compilado e sem `node`; o que depende deles é pulado com o motivo.
- O GitHub roda os testes e a conferência de estilo a cada push e a cada pull request, aqui e no `cloud-agent`.
- O README diz o que é, para quem, o que precisa, como instalar, o que é enviado para fora e o que ainda não está pronto.
- `SECURITY.md`, `CONTRIBUTING.md` e `NOTICE` (temas que vêm do VS Code, MIT).
- Exemplos, testes e specs usam nomes fictícios.
- Duas changes prontas saem de `openspec/changes/`.

## Capacidades

- Nova: `publicacao`.

## Fora desta change

- O histórico do git, que ainda tem os nomes antigos. Reescrever exige `--force`.
- A chave do serviço de fala usada pelo ditado (ver `design.md`).
- Mover arquivos ou dividir classes: etapas 3 a 5.
