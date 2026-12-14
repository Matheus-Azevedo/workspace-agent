<!-- github-issue: Matheus-Azevedo/workspace-agent#22 -->

## Resumo

**Problema.** A run local só fala com o Cursor (`sdk_run.py` → `cursor-sdk`). Quem tem chave da API da Anthropic não usa o Claude no chat deste aplicativo. A extensão Claude Code no painel Extensões não é o caminho: abre outro painel, fora das conversas que o processo grava e o celular lista.

**Proposta.** Conta Claude na aba Conta, com a chave da API conferida antes de gravar. Com essa conta em uso, a run abre o `claude-agent-sdk` (`ClaudeSDKClient`) na pasta cadastrada, no mesmo chat, com direcionar, Parar, continuar e retomar. A chave vai só para o subprocesso do agente. Decisões em `design.md`: provedor por conta em `accounts.json`, uma conta em uso por vez, sem seletor novo no compositor, roteador na frente das duas portas, MCP externo fora desta change.

**Aceite.**

- Conta Claude adicionada, trocada e apagada sem a chave aparecer, e só gravada depois que a Anthropic aceita.
- Run Claude na pasta cadastrada, com o fio (texto, pensamento, ferramenta, plano, tarefas, pergunta), Parar e direcionar.
- Conversa Claude retomada depois de o processo subir de novo, pelo id da sessão.
- A chave Claude fora de `os.environ`, de `api.cursor.com`, de Logs, de `conversations.json` e do celular.
- Contas e conversas do Cursor como antes. Uma run por vez nos dois provedores. Faixa e `editor.html` sem mudança.
- Cada cenário WHEN/THEN com teste nomeado em `code-spec.md`, pytest com SDK falso e sem rede.

**Fora de escopo.** Extensão Claude Code (Open VSX ou Anthropic). Login do claude.ai, OAuth ou assinatura. Bedrock, Claude Platform on AWS, Vertex e Foundry (futuro). Tirar ou trocar o `cursor-sdk`. Servidores MCP externos e plugins na run Claude. Parâmetros do modelo, Context Usage e custo na tela.

**Docs da Anthropic.** [Overview](https://code.claude.com/docs/en/agent-sdk/overview) · [Quickstart](https://code.claude.com/docs/en/agent-sdk/quickstart) · [Python](https://code.claude.com/docs/en/agent-sdk/python) · [Sessions](https://code.claude.com/docs/en/agent-sdk/sessions)

## 1. Decisão e spike

- [ ] 1.1 Passar o ADR-005 de proposto a aceite e alinhar `CONVENCOES-APP.md`, `01-visao-e-escopo.md` e `03-arquitetura-e-stack.md`: o runtime tem dois SDKs, o Cursor continua o padrão, o Claude entra pela conta.
- [ ] 1.2 Spike fora de `src/`, num venv à parte e com uma chave de teste que não entra no git: confirmar se `ClaudeAgentOptions.session_id` fixa o id, se `query()` durante `receive_response()` direciona a run, como `interrupt()` fecha a resposta e se `CLAUDE_CONFIG_DIR` guarda algo da chave. Anotar o resultado em `alteracoes.md` e ajustar `design.md` se preciso.
- [ ] 1.3 Fixar `claude-agent-sdk` no `pyproject.toml`, na versão usada no spike, ao lado do `cursor-sdk`.

## 2. Contas

- [ ] 2.1 `accounts.json` com `provider` por conta, `active_account()` com id, provedor e chave, e a cópia da chave no topo só para conta Cursor. Cobre o requisito Provedor da conta, com os testes dos cenários Arquivo de hoje, Conta Claude em uso e Volta para o Cursor.
- [ ] 2.2 Conferir a chave Claude em `GET /v1/models` antes de gravar, com a lista de modelos na mesma resposta. Cobre os cenários Chave aceita, Chave recusada e Sem rede.
- [ ] 2.3 Adicionar, trocar e apagar conta Claude na aba Conta, com a escolha do provedor no formulário e `claude/<id>/` removido em Apagar. Cobre os cenários Trocar com chave ruim, Apagar conta Claude e Aba Conta (sem login do claude.ai e sem «Claude Code»).
- [ ] 2.4 Detalhes da conta Claude com a frase e o link do Console, e a frase da aba MCP com conta Claude. Cobre os requisitos Detalhes da conta Claude e MCP com conta Claude.

## 3. Adaptador Claude

- [ ] 3.1 Funções puras de mensagem para linha do fio em `claude_run.py`. Cobre o requisito Mensagens no fio, com os testes Texto em pedaços, Ferramenta com resultado, Ferramenta com erro, Plano e tarefas e Fim com erro.
- [ ] 3.2 `ClaudePort` com `open`, `send`, `steer`, `pull`, `cancel`, `resume`, `live` e `close`, chave só em `env`, `CLAUDE_CONFIG_DIR` por conta e import só na run Claude. Cobre os requisitos Run Claude na pasta cadastrada, Chave só no subprocesso, Configuração isolada, Import só na run Claude, Direcionar, continuar e Parar e Retomar depois de subir de novo.
- [ ] 3.3 `AskUserQuestion` por `can_use_tool` na pergunta que já existe. Cobre os cenários Escolher uma opção e Pular.
- [ ] 3.4 Binário ausente e falha do subprocesso, sem `stderr` em Logs. Cobre os cenários Binário ausente e Subprocesso falha.

## 4. Roteador e run

- [ ] 4.1 `ProviderPorts` em `ports.py`, que escolhe a porta pela conta ao abrir e retomar e pelo prefixo do id no resto. Cobre o requisito Adaptador pela conta.
- [ ] 4.2 `Runs` lê a chave da conta em uso pelo provedor, preenche `RunRequest.provider` e não roda o limite do Cursor para conta Claude. Cobre os cenários Claude com Cursor em curso, Conta Cursor segue no Cursor, Cursor não recebe a chave Claude e Sem aviso de limite.
- [ ] 4.3 Ligar `ProviderPorts`, `SdkPort` e `ClaudePort` em `__main__.py`, com pergunta, skills e aviso de mudança nas duas portas. Cobre o cenário Lista do celular.

## 5. Chat

- [ ] 5.1 Lista de modelos pelo provedor da conta em uso e a escolha Claude em `model.json`, na chave `claude`. Cobre os cenários Lista Claude e Escolha separada.
- [ ] 5.2 `chat.html` com o rótulo «Claude Agent» e Padrão no seletor, sem parâmetros, sem aviso de limite e sem Context Usage inventado para a conta Claude. Cobre os cenários Trocar para Claude e Conversa não muda de provedor.

## 6. Caderno

- [ ] 6.1 Quando a implementação for pedida, registrar em `docs/` o que esta change deixou no código, com `claude/<id>/` e o campo `provider` na tabela de arquivos da visão, e o README com o binário do Claude Code que vem no wheel.
