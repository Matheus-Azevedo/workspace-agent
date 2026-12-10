# Visão e escopo

**Data:** 2026-12-01  
**Estado:** aceite para o primeiro corte

## Por que o processo existe

O que foi construído primeiro é este processo. O app no celular dirige agentes de nuvem. A pasta que está nesta máquina, com arquivo modificado e ainda não commitado, pede outro executor. Este processo é esse executor. O app irmão fala com ele. Os dois projetos andam juntos.

O produto agora é um editor de código integrado com esse app. O processo continua o runtime: chave, pastas, run, comandos, modelo e a API do celular. A janela pequena de Configurações e Logs é o que está no ar hoje. O editor a substitui. O celular continua cliente do mesmo processo.

## Quem usa

A pessoa que roda o processo no próprio computador e abre o app no próprio celular. A chave da plataforma é a dela e é gravada nesta janela. Não há chave do projeto nem conta compartilhada.

## O que a solução faz

- Sobe um processo com `cursor-sdk` em runtime local. A janela abre sem barra de endereço e sem abas do navegador. Dentro dela há Configurações e Logs.
- Guarda as pastas cadastradas nessa janela, por exemplo um repositório da Neoron ou um projeto da Inova. A pessoa escolhe o diretório neste computador.
- Recebe a chave da plataforma nessa janela, confirma com a conta e guarda aqui. O celular não a recebe. A tela Diretório local do app lista os modelos e os pontos. Auto é o padrão. A run local usa a escolha.
- Fechar a janela encerra o processo. O atalho da área de trabalho abre esta cópia de novo.
- Mostra o endereço desta máquina na rede da casa e o segredo gerado aqui, para o celular autenticar.
- Liga um túnel de saída, a partir desta janela, para o celular alcançar esta máquina fora de casa.
- Cria um agente novo com `cwd` numa pasta cadastrada.
- Recebe prompt, devolve texto e ferramenta, aceita continuação e cancelamento. A run é dirigida no app.

## Primeiro corte

- Subir e encerrar o processo.
- Aba Configurações para a chave, o celular, o túnel, o atalho da área de trabalho e, por último, a lista de pastas. Os modelos da conta ficam no app. O caminho que não existe nesta máquina não entra. O atalho abre esta cópia do projeto. Fechar a janela encerra o processo.
- Aba Logs para cada ação, cada falha, o retorno e a resposta da run. A chave, o segredo, a URL do túnel e o prompt ficam fora dessa lista.
- Criar agente local, mandar prompt, acompanhar, continuar e cancelar, a partir do app.
- Recusar chamada sem o segredo.
- Manter a chave, o segredo e o token da bridge fora da resposta e do log.

## Fora do primeiro corte

- A evolução da ferramenta é o editor de código integrado ao app. O contrato visual continua `docs/design/editor.html` e a implementação segue esse desenho à risca. A janela é o Code-OSS junto com o processo. A metade que edita é o workbench. A extensão fica com o chat. A change `ide` e a issue 14 foram repartidas, sem corte, nesta ordem: `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor` e `extensoes-do-editor`. A cópia integral está em `openspec/changes/archive/2026-12-09-ide/`. O Cursor não entrega o chat já aberto nele. As conversas nascidas neste processo são as que o celular lista, continua e para. Cada conversa fica na pasta e na conta em que nasceu. Os detalhes da conta mostram o consumo do período, lido da conta, e abrem a conta no cursor.com com o ícone de abrir fora. A barra do fio é a do Cursor. Quando os outros modelos esgotam, o chat troca para o Composer e o aviso fica na mesma largura do compositor. A galeria de extensões é o Open VSX. As extensões já instaladas no Cursor e no VS Code não aparecem sozinhas. O `.vsix` que já está na máquina instala uma cópia aqui. O marketplace da Microsoft fica de fora. A change `conversa-na-janela` descreveu esse agente na janela pequena e foi retirada: o chat não entra em `GET /`. A run continua no app até o chat do editor.
- Retomar a conversa já aberta no editor do Grok Build.
- Remote Control, pareamento do app de iOS e `/remote`.
- Escolher pasta fora da lista cadastrada.
- Enviar a chave da plataforma ao celular.
- Cloud runtime do SDK. A nuvem continua no app, pela Cloud Agents API.
- A run local usa as skills que estão ligadas na aba Skills. A escuta entrega ao celular a mesma pergunta com opções que o chat do editor mostra. A tela das opções é do app, na change `pergunta-na-conversa`. A escuta está em `openspec/changes/skills-na-run/`, sem implementação.

## Onde esta cópia grava

Os dados do editor ficam num diretório só, nesta máquina, fora do repositório editado e fora do Cursor. O caminho é `$XDG_DATA_HOME/workspace-agent` quando a variável existe, e `~/.local/share/workspace-agent` quando não existe. Não é `~/.config/Cursor` nem `~/.cursor`. O chat já aberto no Cursor continua no banco dele.

O processo é dono da raiz. O celular pede pela API e não abre o arquivo.

| Arquivo              | Conteúdo                                                                                                                        | Modo                     |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------- | ------------------------ |
| `accounts.json`      | Contas do Cursor, a chave de cada uma e qual está em uso                                                                        | `0600`                   |
| `folders.json`       | Pastas cadastradas e a pasta escolhida                                                                                          | o da umask               |
| `model.json`         | Modelo escolhido                                                                                                                | o da umask               |
| `phone-secret.json`  | Segredo do celular                                                                                                              | `0600`                   |
| `repositorios.json`  | Token de GitHub e token de GitLab de cada conta                                                                                 | `0600`                   |
| `mcp.json`           | Servidores que a run chama, a conta que entrou em cada um, alcance, estado e segredo. A run chama só os ligados da conta em uso | `0600` se houver segredo |
| `skills.json`        | Quais skills estão ligadas, sem o texto da skill                                                                                | o da umask               |
| `conversations.json` | Cada conversa: id do agente, pasta, conta e o fio, inclusive aba fechada. Sem chave nem segredo                                 | o da umask               |
| `browser/<id>/`      | Cookie e login do navegador dessa conta                                                                                         | `0700`                   |

O Code-OSS desta cópia usa `editor/`, dentro desse diretório, como dados do usuário. Aí ficam layout, zoom, tema, ícones, extensões instaladas e os editores abertos. O arquivo aberto volta por esse workbench. O login que fica no navegador vai para `browser/<id>/` da conta em uso: Entrar, Conectar, o site que a run abre e a página da conta em cursor.com. Não usa o perfil do navegador do sistema. Relogar renova a sessão nesse perfil. Sair deixa o perfil no disco. Apagar remove o perfil dessa conta. O contrato está em `janela-do-editor`, `configuracoes-do-editor`, `chat-do-editor` e `extensoes-do-editor`.

## Glossário

| Termo        | Significado                                                                     |
| ------------ | ------------------------------------------------------------------------------- |
| Pasta        | Diretório já existente nesta máquina. O `cwd` do agente local                   |
| Agente local | Handle do SDK com id `agent-…`, criado por este processo                        |
| Segredo      | Credencial deste processo para o celular. Não é a chave da plataforma           |
| Bridge       | Processo do SDK em `127.0.0.1`. O celular não fala com ela                      |
| Túnel        | Ligação de saída que este processo segura. O celular fora de casa entra por ela |
