## Context

O código de hoje sobe o pacote Python e, em `src/workspace_agent/window.py`, procura `code-oss` e o lança com `--wait`, `--user-data-dir` em `editor/` e `--extensionDevelopmentPath` em `editor-extension/`. O processo é o pai. A janela é o filho. O celular fala com esse processo: segredo, endereço da casa ou túnel. A bridge fica em `127.0.0.1` e o celular não fala com ela.

`configuracoes-do-editor` já pôs Configurações no último ícone da faixa. O desenho dessa janela está fechado em `docs/design/editor.html`. Esta change não mexe nesse arquivo. Ela muda quem a pessoa abre: um aplicativo em que o workbench e o agente sobem juntos. Vem logo depois da issue 16 e antes de `chat-do-editor`.

## Goals / Non-Goals

**Goals:**

- A pessoa abre um aplicativo e o workbench e o agente estão nele.
- O celular continua na mesma API, com o mesmo segredo. A chave fica na máquina.
- O SDK continua `cursor-sdk`. O runtime da run continua local.
- O desenho da janela permanece o que já foi desenhado.

**Non-Goals:**

- Redesenhar `docs/design/editor.html`, a faixa, as metades, as abas de Configurações ou o chat.
- Implementar `chat-do-editor`, `extensoes-do-editor`, `comandos-do-editor` ou `skills-na-run`.
- Trocar o `cursor-sdk` por outro SDK, inclusive por um SDK escrito dentro do workbench.
- Fundir o git deste repositório com o de `Remote-Agent/code-oss`.
- Enviar a chave da plataforma ao celular.
- Abrir a bridge para fora de `127.0.0.1`.
- Marketplace da Microsoft.

## Decisions

### Um aplicativo

O produto que a pessoa abre é o build do fork, com o nome `workspace-agent`. Ao abrir, esse aplicativo sobe o runtime Python no mesmo tempo de vida da janela. Fechar grava o diretório desta cópia e encerra a janela e o runtime. Minimizar deixa os dois no ar. A pessoa não sobe um processo e depois espera outro programa abrir.

O atalho da aba Área de trabalho continua o lançador desta cópia. Ele abre esse aplicativo.

### O agente continua neste runtime

O agente continua o pacote `workspace_agent` com `cursor-sdk`, runtime `local` e `cwd` numa pasta cadastrada. A bridge continua em `127.0.0.1`. Não há segundo SDK dentro de `workbench.desktop.main.js`. O que se junta é a embalagem: a janela e esse runtime nascem e morrem juntos.

Os repositórios continuam dois. O fork recebe as atualizações do `microsoft/vscode`. Este repositório continua o runtime, a extensão e o caderno.

### A API do celular permanece

O app irmão não muda de contrato. Em casa usa o endereço da rede, com o segredo. Fora de casa, com o túnel ligado, usa o endereço do túnel. Quem confere o segredo é este aplicativo. A chave, o segredo e a URL do túnel não entram no log. `GET /conversas` e as rotas que o celular já chama continuam. `GET /` continua sem ser a tela do produto.

### O desenho permanece

`docs/design/editor.html` segue sendo a lei visual. Faixa de 48 pixels, duas metades da mesma largura, listagem de Arquivos que recolhe antes de Open Changes, Configurações no último ícone, chat na metade que fica. Esta change não acrescenta ícone, não move aba e não altera cópia. O chat, a galeria e os comandos continuam nas changes que já os descrevem.

## Risks

- Se o runtime subir depois da janela, o celular encontra a porta fechada no primeiro instante. A escuta precisa estar de pé quando a janela está aberta.
- Se a janela fechar e o runtime ficar, o atalho seguinte sobe uma segunda escuta. Os dois encerram juntos.
