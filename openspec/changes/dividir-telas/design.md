# Desenho

## O que há hoje

| Tela                 | Estilo | Código | Funções |
| -------------------- | ------ | ------ | ------- |
| `chat.html`          | 1.926  | 2.691  | 115     |
| `configuracoes.html` | 834    | 1.545  | 41      |
| `inicio.html`        | 744    | 1.584  | 52      |
| `extensoes.html`     | 175    | 88     | 5       |
| `logs.html`          | 112    | 25     | 0       |
| `extensao.html`      | 40     | 22     | 0       |

- Só 12 regras de estilo são idênticas em duas telas ou mais. O que se repete de fato são as cores: Configurações, Extensões e Logs têm a mesma lista para os três temas; o chat tem a mesma, com poucos valores próprios.
- Os testes fazem 287 conferências no texto das telas, e parte deles roda as funções no `node`.

## Pastas

```
editor-extension/telas/
  comum/          cores.css, base.js (escapar texto, falar com a extensão)
  chat/           chat.html, 5 estilos, 11 arquivos de código
  configuracoes/  configuracoes.html, estilo, um arquivo por aba
  inicio/         inicio.html, estilo, um arquivo por página
  extensoes/  logs/  extensao/
```

| Chat, em `telas/chat/` | O que tem                                                     | Linhas |
| ---------------------- | ------------------------------------------------------------- | ------ |
| `estado.js`            | Elementos da página e o que ela guarda                        | 105    |
| `pedido.js`            | Campo de texto, cursor, desfazer e envio                      | 380    |
| `rascunhos.js`         | Rascunho por aba, com prazo                                   | 160    |
| `ditado.js`            | Gravação e onda do microfone                                  | 200    |
| `comandos.js`          | Menu `/`                                                      | 140    |
| `modelos.js`           | Menus de modelo, modo e uso de contexto                       | 330    |
| `fio.js`               | Blocos da conversa e a rolagem                                | 310    |
| `edicao.js`            | Editar no lugar do balão                                      | 180    |
| `avisos.js`            | Erro, limite, conexão e terminais                             | 220    |
| `desenho.js`           | Aplicar o documento que chega: abas, histórico e o resto      | 250    |
| `ligacoes.js`          | Cliques, teclas e mensagens; é o último e o que inicia a tela | 465    |

Configurações: Conta, Repositórios, MCP, Skills, Temas, Claude e App. Início: Espaços, Novo espaço, Contas, Celular e API. As linhas são aproximadas.

## Decisões

1. **Arquivos carregados pelo editor, não juntados em texto.** A extensão entrega a página com o endereço da pasta `telas/`, e o editor carrega cada arquivo. Provado em 30/12/2026 no VS Code 1.151.1 com sandbox: o estilo e o código do chat, fora do HTML, abriram em 156 a 165 ms, contra 137 a 147 ms com tudo junto (cinco aberturas de cada). A primeira abertura da prova, com tudo junto e a janela ainda subindo, não respondeu e ficou fora da conta.
2. **Scripts comuns, em ordem, sem módulos nem compilação.** Eles dividem as mesmas variáveis, como hoje. Por isso as funções podem ser movidas sem reescrever. Módulos exigiriam decidir quem é dono de cada uma das cerca de 60 variáveis do chat; se um dia valer a pena, os arquivos já estarão separados.
3. **Só roda código da extensão.** `script-src` passa a aceitar só a origem dela, sem `unsafe-inline`, em todas as telas. O chat ganha essa regra, que hoje não tem, e a liberação das imagens da escuta do espaço. O estilo mantém `unsafe-inline`, porque Início e Configurações usam `style=` na estrutura.
4. **Cores comuns só onde já são iguais.** Início e o aviso da extensão têm cores próprias e continuam com elas. O chat redefine as poucas que tem diferentes.
5. **Mover, não reescrever.** O que parecer errado vira anotação.

## Como conferir

- **Texto igual:** juntando os arquivos na ordem em que a página os carrega, o resultado tem de ser o de antes, fora espaços e as cores comuns.
- **Testes:** um ajudante devolve a tela junta, e as 287 conferências continuam as mesmas. Só muda de onde o texto é lido.
- **Imagem igual:** cada tela fotografada antes e depois, nos três temas, com os mesmos dados.
- **eslint** passa a ler o código das telas.
- **Dois testes novos:** toda tela tem a regra de só rodar código da extensão, e todo arquivo da pasta é carregado por alguma tela.

## Ordem

Um commit por passo, cada um com a suíte completa:

1. O carregamento, as cores comuns e as três telas pequenas.
2. Início.
3. Configurações.
4. Estilo do chat.
5. Código do chat.

## Risco

Uma janela aberta guarda o `extension.js` antigo na memória, mas lê a tela do disco na hora de abrir. Depois que os arquivos mudarem de lugar, essa janela não consegue abrir uma tela nova até ser reaberta. Por isso cada passo é preparado numa cópia, e os cinco só entram na pasta em uso de uma vez, seguidos de reabrir as janelas.
