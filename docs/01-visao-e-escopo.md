# Visão e escopo

**Data:** 2026-12-01  
**Estado:** aceite para o primeiro corte

## Por que o processo existe

O app no celular dirige agentes de nuvem. A pasta que está nesta máquina, com arquivo modificado e ainda não commitado, pede outro executor. Este processo é esse executor. O app irmão fala com ele. Os dois projetos andam juntos.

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

- A evolução da ferramenta é a IDE em `openspec/changes/ide/`. O contrato visual é `docs/design/editor.html` e a implementação segue esse desenho à risca. O Cursor não entrega o chat já aberto nele. As conversas nascidas neste processo são as que o celular lista, continua e para. Cada conversa fica na pasta e na conta em que nasceu. A galeria de extensões é o Open VSX. As extensões já instaladas no Cursor e no VS Code não aparecem sozinhas. O `.vsix` que já está na máquina instala uma cópia aqui. O marketplace da Microsoft fica de fora. A change `conversa-na-janela` descreveu o mesmo agente na janela pequena e não é a superfície. A run continua no app até a IDE.
- Retomar a conversa já aberta no editor do Grok Build.
- Remote Control, pareamento do app de iOS e `/remote`.
- Escolher pasta fora da lista cadastrada.
- Enviar a chave da plataforma ao celular.
- Cloud runtime do SDK. A nuvem continua no app, pela Cloud Agents API.
- Skills desta máquina na run local, como a de PDF, e a pergunta com opções no celular. A ideia está em `openspec/changes/skills-na-run/`, sem implementação.

## Glossário

| Termo        | Significado                                                                     |
| ------------ | ------------------------------------------------------------------------------- |
| Pasta        | Diretório já existente nesta máquina. O `cwd` do agente local                   |
| Agente local | Handle do SDK com id `agent-…`, criado por este processo                        |
| Segredo      | Credencial deste processo para o celular. Não é a chave da plataforma           |
| Bridge       | Processo do SDK em `127.0.0.1`. O celular não fala com ela                      |
| Túnel        | Ligação de saída que este processo segura. O celular fora de casa entra por ela |
