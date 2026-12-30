## Why

Durante uma run, o agente pode perguntar com alternativas («Qual banco? Postgres / SQLite»). No editor, o chat mostra um cartão com as opções e a run espera a escolha, sem limite de tempo (`questions.py`, `sdk_run.py`). No celular, essa pergunta não aparece: uma run aberta pelo celular fica parada até alguém responder no editor.

Esta change leva a pergunta ao celular e devolve a escolha à mesma run. A tela com as opções é do app, na change `pergunta-na-conversa` do `../cloud-agent`.

A primeira parte desta change, a run usar só as skills ligadas, já está no código pela `revisao-e-melhorias` (task 13.1, requisito «Skills ligadas na run do chat»). Ela sai daqui.

A `espacos` (#24), de que esta change dependia, já está arquivada: o celular fala com o guia, que encaminha ao espaço dono da conversa.

## What Changes

- Duas rotas novas na escuta do espaço, encaminhadas pelo guia pelo índice agente → espaço, como as outras rotas `/runs/{agentId}/…`:
  - `GET /runs/{agentId}/pergunta`: a pergunta pendente dessa conversa (título, perguntas, opções, se aceita várias), ou 204 sem pergunta.
  - `POST /runs/{agentId}/pergunta`: a escolha (`answers`) ou o pular (`skip`). A run recebe a resposta como se viesse do editor.
- A pergunta é uma só para os dois lados: o que responder primeiro, editor ou celular, vale; o outro passa a ver a pergunta respondida. O fio da conversa registra a resposta como hoje.
- Vale só para a run do Cursor. O provedor `claude` foi descontinuado (ADR-008), e o espaço com a extensão do Claude é só leitura no celular: `GET` responde 204 e `POST`, 409.
- As nove rotas que o app usa hoje não mudam. O app de hoje não chama as rotas novas; a versão com `pergunta-na-conversa` passa a chamá-las enquanto a run está em `running`.

## Capabilities

### New Capabilities

- `pergunta`: a pergunta da run chega ao celular e a escolha volta à mesma run.

### Modified Capabilities

- `guia` (da `espacos`): encaminha também `GET` e `POST /runs/{agentId}/pergunta`.

## Impact

- Código: `http.py` (as duas rotas na escuta do espaço), `runs.py` (ler e responder a pergunta pendente de um agente sem depender do foco da janela), `questions.py` (a resposta de fora do editor) e o encaminhamento do guia.
- O app `../cloud-agent` muda na change `pergunta-na-conversa`, que desenha a tela. Este repositório não toca o app.
- Sem biblioteca nova. Implementação pedida em 30/12/2026.

## Non-goals

- Carregar skills na run: já está no código, pela `revisao-e-melhorias`.
- Desenhar a tela das opções: fica no app.
- Mudar as nove rotas de hoje ou o formato das linhas do fio.
- Prazo para a pergunta: a run continua esperando até alguém responder ou pular.
- Gravar no log o texto da pergunta, a chave ou o segredo.
