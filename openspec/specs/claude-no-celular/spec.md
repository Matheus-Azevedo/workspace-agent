# claude-no-celular

## Purpose

Conversar pelo celular com o Claude de um espaço com a extensão oficial, com a função desligada até a pessoa ligar.

## Requirements

### Requirement: Ligar o Claude pelo celular

O envio num espaço Claude pelo celular SHALL vir desligado. O interruptor SHALL ficar na página Celular do Início, e ligar SHALL pedir confirmação com o aviso do que o celular passa a poder fazer.

#### Scenario: Desligado

- **WHEN** a função está desligada e o celular envia uma mensagem a um espaço Claude
- **THEN** a resposta é 409 com a frase de só leitura, e nenhum processo do Claude é aberto

#### Scenario: Ligar

- **WHEN** a pessoa liga e confirma
- **THEN** os espaços Claude abertos dali em diante aceitam pedidos do celular

### Requirement: Conversar pelo celular

Com a função ligada, o celular SHALL poder começar uma conversa, continuar uma existente e parar a run, com as mesmas rotas do espaço Cursor. Uma conversa SHALL NOT ter dois processos do Claude por ação do celular.

#### Scenario: Conversa fechada

- **WHEN** o celular envia uma mensagem a uma conversa que não está aberta no computador
- **THEN** o Claude responde com o que já foi dito na conversa

#### Scenario: Conversa aberta

- **WHEN** o celular envia uma mensagem a uma conversa aberta na janela do espaço
- **THEN** a mensagem e a resposta aparecem no celular e na janela

#### Scenario: Aberta em outro lugar

- **WHEN** a conversa está em outro processo do Claude que o espaço não alcança
- **THEN** a resposta é 409 com a frase que diz onde continuar, e a mensagem não é enviada

#### Scenario: Janela aberta no meio da run do celular

- **WHEN** a janela abre a conversa com uma run do celular em curso, a run termina e o celular envia outra mensagem
- **THEN** a resposta é 409 até a conversa ser fechada e aberta de novo na janela

#### Scenario: Parar

- **WHEN** a run está em curso e o celular para
- **THEN** o Claude para, e a janela aberta mostra que foi interrompido

### Requirement: Permitir ou negar

Quando o Claude pede licença para uma ação, o celular SHALL receber o que ele quer fazer e SHALL poder permitir ou negar. Permitir SHALL valer só para aquela ação. O texto SHALL passar pela limpeza de segredo.

#### Scenario: Permitir

- **WHEN** o Claude pede para rodar um comando e a pessoa permite no celular
- **THEN** o comando roda uma vez, e o próximo pedido pergunta de novo

#### Scenario: Negar

- **WHEN** a pessoa nega no celular
- **THEN** a ação não acontece, e o Claude é avisado

### Requirement: Uma resposta para os dois lados

Pergunta e permissão SHALL valer pela primeira resposta, da janela ou do celular. O outro lado SHALL deixar de mostrar o pedido.

#### Scenario: Celular primeiro

- **WHEN** a pessoa responde no celular com o cartão aberto na janela
- **THEN** o cartão da janela fecha com a resposta dada

#### Scenario: Janela primeiro

- **WHEN** a pessoa responde na janela e o celular responde depois
- **THEN** o celular recebe 409, e vale a resposta da janela

### Requirement: Credencial só na extensão

O app SHALL usar o programa da extensão sem mudança e o login feito nela. SHALL NOT ler, guardar nem repassar a credencial, nem gravar em log o texto do pedido, da permissão ou da resposta.

#### Scenario: Sem login

- **WHEN** a conta não tem login e o celular envia uma mensagem
- **THEN** o celular recebe a frase que manda entrar pela extensão, no computador
