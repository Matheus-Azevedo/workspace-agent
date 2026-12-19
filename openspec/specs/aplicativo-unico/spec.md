# aplicativo-unico

## Purpose

O que a pessoa abre é um aplicativo. A janela Code-OSS e o runtime Python sobem e encerram juntos. O celular continua cliente da mesma API. O desenho permanece o de `docs/design/editor.html`.

## Requirements

### Requirement: Um aplicativo

Cada espaço SHALL ser um aplicativo: a pessoa SHALL abrir um espaço e encontrar o workbench e o agente daquele espaço já juntos. O runtime Python e o `cursor-sdk` do espaço SHALL subir no mesmo tempo de vida da janela dele. A pessoa SHALL NOT precisar subir um processo e, em seguida, outro programa. Fechar a janela SHALL gravar os dados do espaço e SHALL encerrar a janela e o runtime desse espaço, salvo run em curso, que o runtime termina sem janela. Fechar SHALL NOT encerrar outro espaço nem o guia. Minimizar SHALL deixar os dois no ar.

#### Scenario: Abrir

- **WHEN** a pessoa abre um espaço
- **THEN** a janela e o runtime desse espaço estão no ar juntos
- **THEN** o celular alcança esse espaço pelo guia

#### Scenario: Fechar

- **WHEN** a pessoa fecha a janela de um espaço sem run em curso
- **THEN** os dados do espaço são gravados
- **THEN** a janela e o runtime desse espaço encerram
- **THEN** o guia continua respondendo ao celular

#### Scenario: Minimizar

- **WHEN** a pessoa minimiza a janela
- **THEN** a janela e o runtime continuam no ar
- **THEN** o celular continua alcançando esse espaço

### Requirement: A API do celular permanece

O celular SHALL continuar cliente da mesma API, com o mesmo segredo, agora atendida pelo guia. Em casa SHALL usar o endereço da rede. Fora de casa, com o túnel ligado, SHALL usar o endereço do túnel. A bridge SHALL continuar em `127.0.0.1` e o celular SHALL NOT falar com ela nem com o runtime de um espaço. A chave da plataforma SHALL NOT ir para o celular, para o guia nem para o log. Um pedido sem o segredo SHALL ser recusado.

#### Scenario: Pedido com o segredo

- **WHEN** o celular chama uma rota que já usa, com o segredo
- **THEN** o guia responde como antes
- **THEN** a resposta não traz a chave da plataforma

#### Scenario: Pedido sem o segredo

- **WHEN** o celular chama a mesma rota sem o segredo
- **THEN** o guia recusa

### Requirement: O desenho permanece

A janela de um espaço SHALL continuar igual a `docs/design/editor.html`. A faixa, as duas metades, a listagem de Arquivos que recolhe e Configurações no último ícone SHALL permanecer. Configurações SHALL NOT ter as abas Pastas e App, e a aba de conta SHALL ser Detalhes. O Início SHALL seguir a maquete do Início em `docs/design/`. O desenho SHALL ser atualizado antes do código das telas.

#### Scenario: A janela do espaço

- **WHEN** a pessoa abre um espaço depois desta change
- **THEN** a faixa, as duas metades e Configurações no último ícone estão como em `docs/design/editor.html`
- **THEN** Configurações não tem Pastas nem App

### Requirement: O SDK e os repositórios permanecem

O agente SHALL continuar com runtime local, com `cwd` na raiz principal do espaço e `dirs` nos outros diretórios dele. O SDK da conta SHALL ser o de hoje. O git deste repositório e o git de `Remote-Agent/code-oss` SHALL continuar separados, e esta change SHALL NOT alterar o clone `Remote-Agent/code-oss`.

#### Scenario: A run local

- **WHEN** o celular pede uma run num espaço
- **THEN** o agente nasce com runtime local, `cwd` na raiz principal e `dirs` nos outros diretórios
- **THEN** o SDK usado é o `cursor-sdk` para conta do Cursor
