## MODIFIED Requirements

### Requirement: Ligar publica o endereço da casa

Ligar, na seção Celular do Início, SHALL abrir a ligação de saída do guia para `127.0.0.1` na porta da escuta da casa do guia. A seção SHALL mostrar a URL `https` devolvida, num campo só de leitura, e SHALL dizer que o segredo é o da mesma seção. A seção SHALL oferecer copiar esse endereço.

#### Scenario: Endereço publicado

- **WHEN** a escuta da casa do guia está no ar e a pessoa liga o túnel
- **THEN** o abridor recebe `http://127.0.0.1` e a porta dessa escuta
- **THEN** a seção mostra a URL `https` devolvida, só de leitura
- **THEN** a seção oferece copiar o endereço

## ADDED Requirements

### Requirement: Um túnel por máquina

SHALL haver no máximo um túnel, segurado pelo guia. A janela de um espaço SHALL NOT ligar nem desligar o túnel. Fechar a janela de um espaço SHALL NOT desligar o túnel. Encerrar o guia SHALL desligar o túnel. Pelo túnel, o celular SHALL alcançar todos os espaços, com o mesmo segredo.

#### Scenario: Fechar um espaço com o túnel ligado

- **WHEN** o túnel está ligado e a pessoa fecha a janela de um espaço
- **THEN** a URL continua valendo

#### Scenario: Dois espaços pelo túnel

- **WHEN** o túnel está ligado e há dois espaços
- **THEN** `GET /pastas` pelo túnel traz os dois
