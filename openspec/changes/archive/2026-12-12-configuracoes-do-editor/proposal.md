## Why

O editor precisa das configurações que a janela pequena já fazia, e das que o desenho acrescentou. O processo continua o runtime. O celular continua cliente. Esta change vem depois de `janela-do-editor`. O texto veio da change `ide` e da issue 14, sem corte. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`.

## What Changes

- O menu horizontal segue esta ordem: Conta, Pastas, Repositórios, MCP e plugins, Skills, Temas, App e Área de trabalho.
- Cada aba grava no diretório desta cópia, o de `janela-do-editor`. Conta grava `accounts.json`, Pastas grava `folders.json`, o modelo grava `model.json`, App grava `phone-secret.json`, Repositórios grava `repositorios.json`, MCP e plugins grava `mcp.json` e Skills grava `skills.json`, só o interruptor. Chave, segredo e token ficam em modo `0600`, fora da tela e do log. Tema, zoom e layout ficam em `editor/`.
- A aba Conta guarda mais de uma conta do Cursor. O clique troca a conta em uso sem sair da outra. Detalhes abre a página dessa conta, com o consumo do período lido da conta: Auto e Composer, outros modelos e, quando houver, o gasto sob demanda. O editor não inventa esse número. Se a leitura falhar, a página diz isso e o link fica. O link Abrir a conta no Cursor é texto, com o ícone de abrir fora, e abre https://cursor.com/dashboard. A volta é o texto Contas com a seta, sem botão cheio. Sair tira só essa conta. A chave não aparece. Essa troca substitui o contorno de um atalho de área de trabalho por conta.
- O cadastro de pastas fica na aba Pastas. A pasta escolhida é a que Arquivos e Worktree mostram, e o nome dela fica na barra de título.
- Repositórios conecta GitHub e GitLab da conta em uso. GitHub aparece ligada e GitLab sem conexão. Cada token guarda a conta. A chave não aparece. Bitbucket e Azure não entram.
- O login que fica no navegador usa `browser/<id>/` da conta em uso: Entrar, Conectar, o site que a run abre e a página da conta em cursor.com. Não usa o perfil do navegador do sistema nem o `editor/`. Trocar de conta troca o perfil. Relogar renova a sessão nele. Sair deixa o perfil no disco. Apagar remove o dessa conta.
- MCP e plugins lista os servidores da conta em uso, como no Cursor. Cada servidor em `mcp.json` guarda a conta que entrou e o segredo dela. A mesma conta não repete o nome. Outra conta pode ter o mesmo nome com outro segredo. A run chama só os servidores ligados da conta em uso. Sair tira os servidores dessa conta e deixa os da outra. O comando, o endereço e o segredo não aparecem. O plugin instalado continua nesta cópia. A entrada que ele pede é a da conta que entrou.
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
