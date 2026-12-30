## MODIFIED Requirements

### Requirement: Ligar publica o endereço da casa

Ligar, na seção Celular do Início, SHALL abrir a ligação de saída do guia para `127.0.0.1` na porta da escuta da casa do guia. Enquanto liga, o cartão SHALL dizer isso e SHALL travar os botões. Com a URL `https` devolvida, o guia SHALL conferir por fora se ela já responde, sem usar o segredo do celular. Até responder, o cartão SHALL dizer que prepara o endereço e SHALL NOT dizer que está ligado. Quando responder, SHALL dizer que está pronto, mostrar a URL num campo só de leitura e oferecer copiar. Depois de 10 minutos sem resposta, SHALL avisar da demora e mostrar a URL.

#### Scenario: Endereço publicado

- **WHEN** a escuta da casa do guia está no ar e a pessoa liga o túnel
- **THEN** o abridor recebe `http://127.0.0.1` e a porta dessa escuta
- **THEN** quando o endereço responde por fora, a seção mostra a URL `https`, só de leitura, e oferece copiar

#### Scenario: Endereço ainda não responde

- **WHEN** a URL foi devolvida e ainda não responde por fora
- **THEN** o cartão diz que prepara o endereço e pede para não desligar o túnel
- **THEN** o guia pergunta de novo até responder, desligar ou cair

#### Scenario: Demora fora do normal

- **WHEN** passam 10 minutos sem o endereço responder
- **THEN** o cartão avisa da demora e mostra a URL

#### Scenario: Conferência sem o valor do guia

- **WHEN** alguém pede `/pronto` pelo endereço de fora sem o valor que só o guia conhece
- **THEN** a resposta é 401, como em qualquer pedido sem o segredo

### Requirement: Verificar o cloudflared

A página Túnel SHALL oferecer verificar o `cloudflared`. O resultado SHALL aparecer no cartão, logo acima dos botões, com a hora da conferência. Se o binário estiver no `PATH` ou for um executável em `~/.local/bin/cloudflared`, a página SHALL dizer que está instalado. A seção Túnel SHALL NOT repetir o segredo do celular nem oferecer campo de chave da plataforma. O domínio SHALL NOT receber o caminho do binário e SHALL NOT abrir socket nessa conferência.

#### Scenario: Binário presente

- **WHEN** a pessoa verifica e o binário está no `PATH`
- **THEN** a resposta é 200 e o cartão diz que o cloudflared está instalado e a hora da conferência
- **THEN** a seção Túnel não repete o segredo do celular

#### Scenario: Binário ausente

- **WHEN** a pessoa verifica e o binário não está no `PATH` nem em `~/.local/bin`
- **THEN** a página pergunta se instala o cloudflared
- **THEN** nenhum download começa

#### Scenario: Conferência fora do domínio

- **WHEN** o caso de uso verifica o binário
- **THEN** o domínio não recebe o caminho e nenhum socket foi aberto pelo domínio
