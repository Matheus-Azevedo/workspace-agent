## MODIFIED Requirements

### Requirement: Verificar o cloudflared

A página Túnel, desligada ou caída, SHALL oferecer verificar o `cloudflared`. Se o binário estiver no `PATH` ou for um executável em `~/.local/bin/cloudflared`, a página SHALL dizer que está instalado. A seção Túnel SHALL NOT repetir o segredo do celular nem oferecer campo de chave da plataforma. O domínio SHALL NOT receber o caminho do binário e SHALL NOT abrir socket nessa conferência.

#### Scenario: Binário presente

- **WHEN** a pessoa verifica e o binário está no `PATH`
- **THEN** a resposta é 200 e o corpo diz que o cloudflared está instalado
- **THEN** a seção Túnel não repete o segredo do celular

### Requirement: Túnel começa desligado

A seção Túnel SHALL começar sem endereço de fora. O corpo SHALL dizer que, em casa, o endereço da página Celular continua. A página Configurações SHALL mostrar o segredo na seção Celular. A seção Túnel SHALL NOT repetir esse segredo nem oferecer campo de chave da plataforma.

#### Scenario: Primeira leitura

- **WHEN** o cliente pede `GET /tunel` em `127.0.0.1` antes de ligar
- **THEN** a resposta é 200 e o corpo oferece ligar o túnel
- **THEN** o corpo não tem endereço `https`
- **THEN** o corpo diz que o endereço da página Celular continua
- **THEN** o segredo aparece na seção Celular e a seção Túnel não tem campo de chave
