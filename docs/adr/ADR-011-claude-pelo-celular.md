# ADR-011 — Claude pelo celular

**Estado:** aceito  
**Data:** 2026-12-30

## Contexto

O [ADR-007](ADR-007-extensao-claude.md) deixou o espaço Claude só de leitura no celular. A pessoa quer o mesmo que tem no Cursor: começar, continuar, responder, permitir e parar. O login é da extensão, e o app não pode ler essa credencial.

## Decisão

1. **O programa é o da extensão.** O runtime usa o binário que veio nela, sem mudança, com o login que a pessoa fez nela. Ele não lê `.credentials.json` e não passa chave.
2. **Conversa fechada ou nova.** O runtime do espaço abre o Claude em `stream-json`, por uma run, com os argumentos que a extensão usa. O processo sai logo depois da resposta e aparece para a Anthropic como `sdk-cli`, o que ele é.
3. **Conversa aberta na janela.** `claudeCode.claudeProcessWrapper`, configuração da própria extensão, aponta para a ponte (`claude/bridge.py`). Ela repassa cada linha como veio e aceita o runtime por um socket `0600` na pasta do espaço.
4. **Um dono por conversa.** Conversa aberta num processo que a ponte não alcança recebe `409`. Também recebe `409` a que a janela abriu no meio de uma run do celular, até ser fechada e aberta de novo: aquele Claude não sabe o que foi dito depois.
5. **Permissão.** Vale só para a ação pedida, e a primeira resposta vence. A outra ponta deixa de mostrar o cartão.
6. **Desligado de fábrica.** O interruptor fica na página Celular do Início, com aviso, e vale para a máquina.
7. **Emenda.** Muda o item 5 do ADR-007: o espaço é só leitura no celular quando a função está desligada. O app não escreve nos arquivos de sessão; quem escreve é o Claude.

## Consequências

- O formato `stream-json` da extensão pode mudar. A ponte repassa o que não conhece: o envio pelo celular falha, e a janela continua.
- A janela não mostra ao vivo a run que o celular começou com a conversa fechada. Abrir a conversa depois traz tudo.
- As regras públicas da Anthropic, lidas em 2026-12-30, não respondem a este caso e pesam contra divulgar a função. A favor: a pessoa pode entrar com a própria assinatura no programa do Claude Code sem mudança, e esta função não o muda nem toca na credencial. Contra: ferramenta de terceiros, inclusive de código aberto, deve usar chave de API; quem desenvolve não pode encaminhar pedidos pela assinatura dos usuários; e o acesso automático exige chave ou permissão explícita. Nenhuma página diz em qual dos dois lados cai abrir o programa no computador da própria pessoa.
- A função continua desligada de fábrica, com aviso, e só é divulgada com a autorização da Anthropic, que atende essa dúvida pelo contato de vendas.

## Referências

- [Regras de uso do Claude Code](https://code.claude.com/docs/en/legal-and-compliance)
- [Entrar na conta do Claude](https://support.claude.com/en/articles/13189465-logging-in-to-your-claude-account)
- [Termos para pessoas físicas](https://www.anthropic.com/legal/consumer-terms)
- `openspec/changes/archive/2026-12-30-claude-no-celular/`
