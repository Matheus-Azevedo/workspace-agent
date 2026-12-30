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
