# aplicativo-unico

## Purpose

O que a pessoa abre é um aplicativo. A janela Code-OSS e o runtime Python sobem e encerram juntos. O celular continua cliente da mesma API. O desenho permanece o de `docs/design/editor.html`.

## Requirements

### Requirement: Um aplicativo

A pessoa SHALL abrir um aplicativo e encontrar o workbench e o agente já juntos. O runtime Python e o `cursor-sdk` SHALL subir no mesmo tempo de vida dessa janela. A pessoa SHALL NOT precisar subir um processo e, em seguida, outro programa. Fechar a janela SHALL gravar o diretório desta cópia e SHALL encerrar a janela e o runtime. Minimizar SHALL deixar os dois no ar.

#### Scenario: Abrir

- **WHEN** a pessoa abre o aplicativo
- **THEN** a janela e o runtime estão no ar juntos
- **THEN** a escuta do celular responde

#### Scenario: Fechar

- **WHEN** a pessoa fecha a janela
- **THEN** o diretório desta cópia é gravado
- **THEN** a janela e o runtime encerram
- **THEN** a escuta do celular não responde mais

#### Scenario: Minimizar

- **WHEN** a pessoa minimiza a janela
- **THEN** a janela e o runtime continuam no ar
- **THEN** a escuta do celular continua respondendo

### Requirement: A API do celular permanece

O celular SHALL continuar cliente da mesma API, com o mesmo segredo. Em casa SHALL usar o endereço da rede. Fora de casa, com o túnel ligado, SHALL usar o endereço do túnel. A bridge SHALL continuar em `127.0.0.1` e o celular SHALL NOT falar com ela. A chave da plataforma SHALL NOT ir para o celular nem para o log. Um pedido sem o segredo SHALL ser recusado.

#### Scenario: Pedido com o segredo

- **WHEN** o celular chama uma rota que já usa, com o segredo
- **THEN** o aplicativo responde como antes
- **THEN** a resposta não traz a chave da plataforma

#### Scenario: Pedido sem o segredo

- **WHEN** o celular chama a mesma rota sem o segredo
- **THEN** o aplicativo recusa

### Requirement: O desenho permanece

A janela SHALL continuar igual a `docs/design/editor.html`. A faixa, as duas metades, a listagem de Arquivos que recolhe e Configurações no último ícone SHALL permanecer. Esta change SHALL NOT acrescentar ícone, SHALL NOT mover aba e SHALL NOT alterar a cópia da janela.

#### Scenario: A janela já desenhada

- **WHEN** a pessoa abre o aplicativo depois desta change
- **THEN** a faixa, as duas metades e Configurações no último ícone estão como em `docs/design/editor.html`
- **THEN** não há tela nova

### Requirement: O SDK e os repositórios permanecem

O agente SHALL continuar `cursor-sdk` com runtime local e `cwd` numa pasta cadastrada. SHALL NOT entrar outro SDK. O git deste repositório e o git de `Remote-Agent/code-oss` SHALL continuar separados.

#### Scenario: A run local

- **WHEN** o celular pede uma run numa pasta cadastrada
- **THEN** o agente nasce com runtime local e `cwd` nessa pasta
- **THEN** o SDK usado é o `cursor-sdk`
