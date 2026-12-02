## Context

`src/` ainda não existe. O caderno já decidiu o processo Python, a janela Chromium em `--app` e as camadas. Esta change só coloca o processo de pé. Pasta, chave, segredo, túnel e run ficam nas changes seguintes. A fundação do `cloud-agent` não é dependência.

## Goals / Non-Goals

**Goals:**

- Pacote `workspace_agent` importável e um ponto de entrada que sobe e encerra o processo.
- Escuta só em `127.0.0.1`, com a porta escolhida na hora de subir.
- Página que diz que o processo está no ar, aberta em Chrome ou Edge com `--app`.
- Testes com pytest, sem rede, sem chave e sem a bridge.

**Non-Goals:**

- Páginas Pastas, Chave, Celular e Túnel.
- `cursor-sdk`, bridge, segredo e qualquer escuta fora de `127.0.0.1`.
- Instalar navegador. Se Chrome e Edge faltarem, o processo continua no ar e a janela não abre.

## Decisions

1. A biblioteca HTTP é a da stdlib. Não entra framework. O adaptador amarra o servidor em `127.0.0.1` e porta `0`, e publica o endereço efetivo para a janela.
2. O domínio guarda só se o processo está no ar ou parado. Ele não abre socket, não lê ambiente e não conhece navegador. Quem escuta é o adaptador HTTP. Quem abre a janela é o adaptador de janela.
3. A janela usa o Chrome ou o Edge já instalado, com `--app` apontando para o endereço de loopback. Um diretório de perfil próprio evita misturar com a janela do dia a dia. O Firefox não entra. Sem os dois motores, o adaptador devolve janela fechada e o processo segue.
4. O teste troca o lançador por um gravador. Nenhum teste abre navegador nem sai de `127.0.0.1`.
5. `pyproject.toml` declara o pacote em `src/` e o pytest. `cursor-sdk` fica de fora até a change da run.

## Risks / Trade-offs

- [A porta muda a cada subida] → A janela lê o endereço efetivo. Nada no caderno fixa a porta.
- [Chrome e Edge ausentes] → O processo permanece no ar e a página continua em `127.0.0.1`. A pessoa vê a falha da janela no encerramento do lançador, não uma queda do processo.
- [A página desta change não é a do produto] → As changes seguintes trocam o miolo. O contrato daqui é só a origem `127.0.0.1` e a janela `--app`.
