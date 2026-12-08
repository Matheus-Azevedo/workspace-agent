## Context

O processo já guarda a chave nesta máquina, cadastra pastas, abre run local com o SDK e atende o celular. A janela pequena só configura e mostra log. A pessoa quer a ferramenta evoluindo para a IDE que ela desenhou, com o mesmo arranjo do Cursor que ela usa, pintada com o Dark+ desta máquina.

A base é o Code-OSS. O agente, a conta, os modelos e os comandos vêm do SDK e do processo já feitos. A interface é uma extensão. O fork do Code-OSS só entra se um patch do workbench for inevitável. O marketplace proprietário da Microsoft não entra.

## Goals / Non-Goals

**Goals:**

- Reproduzir `docs/design/editor.html` sem reinterpretar layout, ordem, cores ou cópia.
- Manter o processo como runtime e o celular como cliente.
- Persistir o que o Cursor persiste ao fechar a janela.

**Non-Goals:**

- Implementar nesta change.
- Construir o chat em `GET /`. Isso era a change `conversa-na-janela`.
- Importar o chat aberto no editor do Cursor. RNF-003 continua.
- Skills na run e retomada depois de encerrar o processo. Continuam em `skills-na-run` e `retomar-conversa`.
- Conectores de browser, Postman e Jira. O `/` pode listar o comando. O conector não entra aqui.
- Subagentes, até o SDK local expôr o mesmo recurso.

## Decisions

### O desenho manda

`docs/design/editor.html` é a lei visual. Texto desta change só explica o comportamento. Se um implementador divergir do HTML, o HTML ganha. Dados de Ana, `loja-api` e Farmácia digital são fictícios. A estrutura não é.

### Uma metade fica, a outra troca

O programa abre como o editor. O chat ocupa uma metade e não sai. A outra metade mostra exatamente um destes: Arquivos, Worktree, Terminal, Logs, Extensões, Configurações. Abrir outro substitui o que estava. O anterior sai. Não há colunas extras.

### Barra de ícones

A faixa tem 48 pixels, fundo `#333333`. Só ícones, de cima para baixo: Arquivos, Worktree, Terminal, Logs, Extensões. Configurações fica no fim, separada. O ícone escolhido fica branco, com a marca branca na borda esquerda. Os outros ficam em branco a 50%. O nome continua no rótulo acessível.

### Cores de abertura

O tema em uso ao abrir é o Dark+, o tema ativo neste Cursor.

| Parte                             | Cor                                |
| --------------------------------- | ---------------------------------- |
| Editor e chat                     | `#1E1E1E`                          |
| Barra de título                   | `#3C3C3C`                          |
| Árvore, cartões, compositor       | `#252526`                          |
| Texto                             | `#CCCCCC`, código `#D4D4D4`        |
| Seleção de arquivo e item de menu | `#04395E`                          |
| Barra de status                   | `#007ACC`, texto branco, 22 pixels |
| Palavra-chave                     | `#569CD6`                          |
| Nome de função                    | `#DCDCAA`                          |
| Borda de controle                 | `#454545`                          |

A barra de status, da esquerda para a direita, mostra o ramo, erros e avisos. Da direita para a esquerda, linha e coluna, espaços, encoding e linguagem.

### Pastas

O produto só cadastra pastas. O cadastro fica em Configurações, aba Pastas: nome, caminho, Retirar e Escolher pasta. Não se navega o disco inteiro em Arquivos.

Escolher uma pasta nessa lista é a pasta aberta. Arquivos mostra só os arquivos dela. Worktree mostra só as árvores dela. A barra de título mostra o nome dessa pasta. No desenho, `loja-api` começa escolhida, com `health.ts` e `app.ts`. Farmácia digital troca para `estoque.ts`, `pedido.ts` e as árvores `Farmácia digital` e `farmacia-estoque`.

### Configurações

Menu horizontal no topo da metade: Conta, Pastas, Temas. Uma aba por vez.

Conta é o cartão do Cursor mais a chave. O cartão tem inicial, nome, e-mail, plano, uso incluído com a data de renovação, Abrir painel e Sair. A chave está gravada neste computador. O celular não a recebe. A chave em si não aparece. Há Trocar e Apagar.

Pastas é o cadastro descrito acima. A escolhida fica marcada.

Temas são as três personalizações desta máquina, em cartões: Dark+ (em uso, barra azul), Cursor Dark (barra escura) e Cursor Light (claro). O cartão marcado tem contorno `#007FD4`.

File Icon Theme e Product Icon Theme são o mesmo controle do resto da janela, não o select nativo do navegador. A lista abre por cima, no fundo `#252526`, item marcado em `#04395E`. File Icon Theme começa em Material Icon Theme e oferece None, Minimal (Cursor), Seti (Cursor), Material Icon Theme e VSCode Icons. Product Icon Theme começa em Default, o único desta máquina.

### Extensões

A metade mostra a busca «Buscar extensões no Marketplace», a seção Instaladas e a seção Recomendadas. Cada item tem marca, nome, uma linha e o estado Ativa ou o botão Instalar. Os nomes do desenho são fictícios.

### Chat

Abas, uma conversa visível. `+` abre outra. `×` fecha só aquela aba. O fio tem o pedido num bloco `#2D2D2D`, a ferramenta numa linha com `›` e a resposta em texto puro. O compositor é um cartão com o placeholder «Pedir uma continuação», os botões Agente e o modelo, e o envio circular claro.

Histórico abre a lista das conversas salvas, inclusive a aba que já foi fechada. Escolher uma abre a aba de novo com o fio intacto.

Agente abre o menu de modos, para cima: Agente (edita arquivos e executa comandos), Plan, Debug e Ask. O nome escolhido fica no botão.

O modelo abre o seletor do Cursor: busca «Buscar modelos...», Auto como padrão da conta, o modelo marcado e os parâmetros dele. No desenho o marcado é Grok 4.7, com Contexto 256K, Esforço Medium e Fast ligado, e os outros modelos desta conta: Composer 2.5, Sonnet 4.5, Opus 4.5 e Grok 4.6. A lista real vem da conta. O arranjo é o do desenho.

### Zoom

Ctrl e + aumentam. Ctrl e - diminuem. Cada passo é 0,1, entre 0,5 e 2. Ctrl e 0 volta a 1. O atalho vale para a janela inteira.

### Persistência

Fechar a janela não apaga. Continuam as conversas, abertas ou só no histórico, a pasta escolhida, o arquivo aberto e as configurações. O processo que morre ao fechar a janela pequena de hoje não é o modelo desta IDE. A retomada depois de o processo cair continua em `retomar-conversa`.

## Risks / Trade-offs

- Duas changes descrevem chat. Vale esta. `conversa-na-janela` não se aplica como página.
- O Dark+ desta máquina e o Cursor Dark do tema glass não são o mesmo. A abertura usa o Dark+, porque é o tema ativo do editor nesta máquina.
- Worktree está no desenho. Não entra implementação de worktree de git além do que o desenho mostra, até a pessoa pedir.
