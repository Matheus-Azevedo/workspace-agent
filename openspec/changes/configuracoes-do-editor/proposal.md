## Why

O editor precisa das configurações que a janela pequena já fazia, e das que o desenho acrescentou. O processo continua o runtime. O celular continua cliente. Esta change vem depois de `janela-do-editor`. O texto veio da change `ide` e da issue 14, sem corte. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`.

## What Changes

- O menu horizontal segue esta ordem: Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App e Área de trabalho.
- A aba Conta guarda mais de uma conta do Cursor. O clique troca a conta em uso sem sair da outra. Detalhes abre a página dessa conta, com o consumo do período lido da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O editor não inventa esse número. Se a leitura falhar, a página diz isso e o link fica. O link Abrir a conta no Cursor é texto, com o ícone de abrir fora, e abre https://cursor.com/dashboard. A volta é o texto Contas com a seta, sem botão cheio. Sair tira só essa conta. A chave não aparece. Essa troca substitui o contorno de um atalho de área de trabalho por conta.
- O cadastro de pastas fica na aba Pastas. A pasta escolhida é a que Arquivos e Worktree mostram, e o nome dela fica na barra de título.
- Repositórios conecta GitHub e GitLab. GitHub aparece ligada e GitLab sem conexão. A chave não aparece. Bitbucket e Azure não entram.
- MCP e plugins lista servidores e plugins como no Cursor. O comando, o endereço e o segredo não aparecem.
- Skills lista as skills instaladas por grupo. Desligar não apaga o arquivo. A pasta da pessoa começa vazia.
- Temas oferece Dark+, Cursor Dark e Cursor Light. File Icon Theme começa em Material Icon Theme e pinta a lista, a aba aberta e a busca. None deixa só o nome. Product Icon Theme não troca o ícone do arquivo.
- App reúne cabo, Wi-Fi e túnel, com o mesmo segredo que o celular já usa. O túnel começa desligado.
- Área de trabalho grava um lançador desta cópia. Não é um instalador e não é um atalho por conta.

## Capabilities

### New Capabilities

- `configuracoes-do-editor`: as abas de Configurações do editor, como em `docs/design/editor.html`.

### Modified Capabilities

## Impact

- Depende da casca em `janela-do-editor`. O chat que reage à pasta e à conta vem em `chat-do-editor`.
- Não se implementa código até que seja pedido.
