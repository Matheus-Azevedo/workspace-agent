# publicacao

## Purpose

Manter o repositório pronto para quem chega: testes que passam em qualquer clone, documentos em dia e nada pessoal.

## Requirements

### Requirement: Testes num clone limpo

Os testes SHALL passar num clone novo, com o `HOME` vazio, sem o editor compilado e sem `node`. O teste que depende de um dos dois SHALL ser pulado com o motivo, e SHALL NOT impedir os outros testes do mesmo arquivo.

#### Scenario: Sem o editor compilado

- **WHEN** `.editor/out` não existe e a pessoa roda `pytest`
- **THEN** só os testes que leem o editor são pulados, e o motivo aparece
- **THEN** os outros passam

### Requirement: Verificação a cada push

Cada push em `main` e cada pull request SHALL rodar os testes e a conferência de estilo no GitHub, sem segredo e com permissão só de leitura.

#### Scenario: Teste quebrado

- **WHEN** um pull request quebra um teste
- **THEN** a verificação falha e diz qual

### Requirement: Nada pessoal no que é publicado

Exemplos, testes, desenhos e specs SHALL usar nomes fictícios. O repositório SHALL NOT trazer nome de projeto de trabalho, caminho pessoal, chave ou segredo de verdade.

#### Scenario: Exemplo de espaço

- **WHEN** um documento ou teste precisa de um projeto de exemplo
- **THEN** o nome é inventado

### Requirement: README para quem chega

O README SHALL dizer o que o projeto é, o que ele precisa, como instalar, o que sai do computador e o que ainda não está pronto. SHALL dizer que não é oficial.

#### Scenario: Quem nunca viu o projeto

- **WHEN** a pessoa abre a página do repositório
- **THEN** encontra o que precisa ter antes de instalar e os limites atuais, sem ler as specs
