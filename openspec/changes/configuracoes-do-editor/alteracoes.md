# Alterações durante a construção

## 2026-12-12 — A tela sai de `GET /`, as rotas antigas ficam

`GET /` deixou de desenhar Configurações e Logs. As oito abas ficam no último ícone da faixa e gravam no diretório desta cópia.

As rotas `/chave`, `/pastas`, `/celular`, `/tunel`, `/atalho` e `/logs` continuam a responder. O processo segue dono dessas ações, e as changes anteriores já as testam por aí. A janela não abre essas rotas.

A aba App mostra o segredo do celular, como `docs/design/editor.html` e o cenário dessa aba. A chave da plataforma, o token e o segredo de MCP não entram na tela nem no log.

A prévia do ícone de arquivo pinta a pasta e o TypeScript no documento da aba. O desenho no workbench, na aba aberta e na busca depende do tema instalado, que fica em `extensoes-do-editor`. A troca para o Composer, sem o sinal do período, fica bloqueada por `composer_allowed`. O fio que mostra essa troca fica em `chat-do-editor`.
