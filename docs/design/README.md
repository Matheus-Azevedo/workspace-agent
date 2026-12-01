# Janela do workspace-agent

A janela local configura o que é deste processo: pastas, chave da plataforma, segredo do celular e o túnel de saída. A run não aparece aqui. Quem dirige a run é o app.

No produto, o processo abre essa janela sem barra de endereço e sem abas. O motor é o Chrome ou o Edge já instalado, em modo aplicativo, na origem `127.0.0.1`. O Firefox não oferece essa janela.

Como ver o desenho: abra [`index.html`](index.html) no navegador. Esse arquivo, sim, aparece com barra e abas. Os dados são fictícios.

| Página  | Arquivo                      | O que mostra                                                                      |
| ------- | ---------------------------- | --------------------------------------------------------------------------------- |
| Pastas  | [pastas.html](pastas.html)   | Lista, vazia, escolha, gravando, recusa e retirada                                |
| Chave   | [chave.html](chave.html)     | Sem chave, validando, gravada, recusada, sem permissão, sem rede, trocar e apagar |
| Celular | [celular.html](celular.html) | Endereço da casa e segredo, confirmação de gerar outro, gerando                   |
| Túnel   | [tunel.html](tunel.html)     | Desligado, ligando, ligado, caiu e desligar                                       |
