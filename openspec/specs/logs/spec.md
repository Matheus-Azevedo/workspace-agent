# logs

## Purpose

Mostrar na janela o que o processo fez, sem chave, segredo, URL pública nem prompt.

## Requirements

### Requirement: Aba Logs

A janela SHALL oferecer a aba Logs em `GET /logs`. Sem registros, o corpo SHALL dizer que não há registro. Com registros, SHALL listar o mais recente primeiro. Cada linha SHALL mostrar a hora, a parte, o que aconteceu e o retorno. Quando a run responde, a linha SHALL incluir essa resposta. Uma falha SHALL incluir o motivo. Um erro SHALL aparecer marcado. O corpo SHALL NOT conter a chave da plataforma, o segredo do celular, a URL pública do túnel nem o texto do prompt. O domínio SHALL NOT receber essas linhas.

#### Scenario: Lista vazia

- **WHEN** o processo subiu e ninguém agiu, e o cliente pede `GET /logs`
- **THEN** a resposta é 200 e o corpo diz que não há registro além da subida
- **THEN** o corpo mostra as abas Configurações e Logs

#### Scenario: Ação na lista

- **WHEN** a pessoa cadastra uma pasta e abre `GET /logs`
- **THEN** o corpo contém a linha de que a pasta foi cadastrada, com a parte Pastas e a hora
- **THEN** essa linha aparece antes de uma ação mais antiga

#### Scenario: Erro marcado

- **WHEN** uma ação falha com a frase de que nada foi gravado
- **THEN** essa linha está marcada como erro e diz por que a pasta não entrou

#### Scenario: Segredo fora do log

- **WHEN** a pessoa gera outro segredo e abre `GET /logs`
- **THEN** o corpo diz que um segredo novo foi gerado
- **THEN** o corpo não contém o valor do segredo

#### Scenario: URL do túnel fora do log

- **WHEN** o túnel liga e devolve uma URL `https`
- **THEN** o log da aba não contém essa URL

#### Scenario: Falha da run sem o prompt

- **WHEN** o celular pede uma run e o processo recusa
- **THEN** a aba Logs mostra a frase da recusa
- **THEN** o texto do prompt não entra nessa aba

#### Scenario: Retorno e resposta da run

- **WHEN** o celular abre uma run e depois lê a resposta
- **THEN** a aba Logs mostra o retorno da abertura, a resposta e o retorno da ferramenta
- **THEN** ler de novo a mesma run não repete essa resposta
- **THEN** o texto do prompt e a chave não entram nessa aba

#### Scenario: Domínio sem o log

- **WHEN** o caso de uso grava uma linha
- **THEN** o domínio não recebe o texto e nenhum socket foi aberto pelo domínio
