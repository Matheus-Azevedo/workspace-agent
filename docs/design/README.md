# Janela do workspace-agent

A janela local tem duas abas: Configurações e Logs. Configurações reúne chave, com a lista de modelos abaixo da conta, celular, túnel, o atalho da área de trabalho e, por último, a lista de pastas. A run não aparece aqui. Quem dirige a run é o app. Fechar a janela encerra o processo.

No produto, o processo abre essa janela sem barra de endereço e sem abas. O motor é o Chrome ou o Edge já instalado, em modo aplicativo, na origem `127.0.0.1`. O Firefox não oferece essa janela.

Como ver o desenho: abra [`index.html`](index.html) no navegador. Esse arquivo, sim, aparece com barra e abas. Os dados são fictícios.

| Página        | Arquivo                                  | O que mostra                                                                                                                                      |
| ------------- | ---------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| Configurações | [configuracoes.html](configuracoes.html) | Chave e modelos, celular, túnel, atalho e, por último, a lista de pastas                                                                          |
| Logs          | [logs.html](logs.html)                   | Ação e erro, o mais recente primeiro. A lista cresce quando chega um registro.                                                                    |
| Pastas        | [pastas.html](pastas.html)               | Detalhe do bloco: lista, vazia, escolha, gravando, recusa e retirada                                                                              |
| Chave         | [chave.html](chave.html)                 | Sem chave, validando, gravada, recusada, sem permissão, sem rede, trocar e apagar                                                                 |
| Celular       | [celular.html](celular.html)             | Endereço da casa e segredo, confirmação de gerar outro, gerando                                                                                   |
| Túnel         | [tunel.html](tunel.html)                 | Desligado, ligando, ligado, caiu e desligar                                                                                                       |
| Editor        | [editor.html](editor.html)               | Duas metades. O chat fica em abas e o histórico continua depois de fechar a janela. Arquivos e worktree seguem a pasta escolhida em Configurações |
