<!-- github-issue: Matheus-Azevedo/workspace-agent#13 -->

## 1. Página

- [ ] 1.1 Abrir `GET /` na conversa, com as abas Conversas, Configurações e Logs, e mover Configurações para `/configuracoes` sem campo de prompt. Cobre o requisito Página identifica o processo, com os testes dos cenários Leitura da raiz e Configurações sem prompt.

## 2. Fio e compositor

- [ ] 2.1 Desenhar a página no arranjo do chat do editor, com a pintura de `docs/design`: lista, fio e compositor. A página mostra um item por agente, com pedido, resposta e ferramenta, sem chave nem segredo. Cobre o requisito Fio na janela, com o teste do cenário Conversa com um pedido.
- [ ] 2.2 Enviar outro prompt no mesmo agente, abrir conversa numa pasta cadastrada e parar a run em curso. O prompt não entra na aba Logs. Cobre o requisito Enviar, conduzir e parar, com os testes dos cenários Outro prompt na mesma conversa e Parar.
- [ ] 2.3 Confirmar no SDK local o método de conduzir a run em curso e ligar o compositor a esse método. Sem o método, não prometer a condução na tela. Cobre o requisito Enviar, conduzir e parar, com o teste do cenário Conduzir a run em curso.

## 3. Modelo e comandos

- [ ] 3.1 Mostrar no compositor a escolha gravada e gravar a troca no mesmo arquivo que o app lê, sem a chave. Cobre o requisito Modelo no compositor, com os testes dos cenários Escolha já gravada e Troca na página.
- [ ] 3.2 Listar no `/` o nome e a descrição dos comandos da pasta e de `~/.cursor/commands/`, sem o corpo, e enviar o nome para a run receber o corpo. Cobre o requisito Comandos no compositor, com os testes dos cenários Lista sem o corpo e Envio do nome.

## 4. Caderno

- [ ] 4.1 Quando a implementação for pedida, registrar na visão que a janela dirige a run com o agente, o `steer`, o modelo e os comandos usados no Cursor.
