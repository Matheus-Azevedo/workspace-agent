## ADDED Requirements

### Requirement: Sandbox do editor

A janela SHALL abrir com a sandbox do Electron sempre que ela funcionar neste computador, e SHALL usar `--no-sandbox` só quando não funcionar. O instalador SHALL oferecer o perfil do AppArmor quando o sistema o exigir. A falta do perfil SHALL NOT impedir a janela de abrir.

#### Scenario: Sandbox disponível

- **WHEN** o Electron consegue criar a sandbox
- **THEN** a janela abre sem `--no-sandbox`

#### Scenario: Sandbox bloqueada

- **WHEN** o sistema não deixa o Electron criar a sandbox
- **THEN** a janela abre com `--no-sandbox`

#### Scenario: Perfil pelo instalador

- **WHEN** o sistema exige perfil e ele não existe
- **THEN** o passo `sandbox` pede a senha de administrador e grava o perfil só para o Electron desta cópia

### Requirement: Editor montado da versão oficial

O instalador SHALL montar o editor com a versão do VS Code escrita em `editor/VERSAO`, conferida pelo commit, e com as mudanças de `editor/`. Quando elas mudarem, SHALL refazer a pasta e compilar de novo. SHALL NOT tocar numa pasta com trabalho não guardado, nem trocar o editor com o aplicativo aberto.

#### Scenario: Primeira instalação

- **WHEN** a pasta do editor não existe
- **THEN** o instalador baixa a versão oficial, confere o commit e aplica as mudanças

#### Scenario: Mudanças novas

- **WHEN** `editor/` mudou desde que a pasta foi montada
- **THEN** o instalador refaz a pasta e a compilação deixa de valer

#### Scenario: Trabalho não guardado

- **WHEN** a pasta do editor tem mudança não guardada
- **THEN** o passo falha e nada nela muda

### Requirement: Editor empacotado no GitHub

A compilação do editor pronto SHALL rodar no GitHub, só quando alguém a acionar, com permissão apenas de leitura. Ela SHALL gravar o SHA-256 ao lado do arquivo e SHALL NOT publicar versão.

#### Scenario: Rotina acionada

- **WHEN** alguém aciona `empacotar-editor.yml`
- **THEN** o arquivo do editor e o SHA-256 ficam sete dias na execução, com tempo, memória e tamanhos no resumo
