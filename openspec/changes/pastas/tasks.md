<!-- github-issue: Matheus-Azevedo/workspace-agent#3 -->

## 1. Domínio

- [x] 1.1 Guardar nome e caminho no domínio e recusar nome vazio, nome repetido e caminho que não é absoluto, sem socket e sem consultar o disco. Cobre o requisito Domínio não consulta o disco, com o teste do cenário Recusa no domínio.

## 2. Casos de uso

- [x] 2.1 Cadastrar um diretório que existe e gravar a lista no JSON desta máquina. Cobre o requisito Cadastrar diretório existente, com o teste do cenário Cadastro aceite.
- [x] 2.2 Recusar nome repetido, nome vazio, caminho relativo e caminho que não é pasta, sem alterar a lista. Cobre os requisitos Nome repetido não muda a lista, Nome vazio não muda a lista e Caminho inválido não muda a lista.
- [x] 2.3 Retirar o nome da lista e deixar o diretório no disco. Cobre o requisito Retirar não apaga o diretório, com o teste do cenário Retirada confirmada.
- [x] 2.4 Ler de novo a lista gravada. Cobre o requisito Lista sobrevive ao arranque, com o teste do cenário Novo arranque.

## 3. Página

- [x] 3.1 Em `GET /`, identificar `workspace-agent`, oferecer pasta e, com a lista vazia, dizer que não há pasta. Sem chave, segredo ou túnel. Cobre os requisitos Página identifica o processo e Lista vazia.
- [x] 3.2 Escolher pelo seletor injetado, mostrar o caminho e sugerir o nome do diretório. Se o seletor não devolver caminho, a lista fica igual e o cadastro não abre. Cobre o requisito Escolher pasta no computador.
- [x] 3.3 Cadastrar, recusar e retirar pela página. Na recusa, a página diz que nada foi gravado. Cobre os cenários Nome já usado, Nome vazio, Caminho que não é pasta e Retirada confirmada na página.
