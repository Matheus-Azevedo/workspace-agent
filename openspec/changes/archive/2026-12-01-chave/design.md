## Context

A fundação escuta em `127.0.0.1` e a página Pastas já liga para `/chave`. Essa rota ainda responde 404. O caderno manda gravar a chave da plataforma nesta janela, confirmar na conta antes e não devolvê-la ao celular (RF-007, RNF-001, ADR-002). O desenho está em `docs/design/chave.html`.

O domínio de pastas não abre socket e não lê segredo. A confirmação da conta é rede. Ela fica no adaptador.

## Goals / Non-Goals

**Goals:**

- Página Chave com os estados do desenho: sem chave, gravada, recusada, sem permissão, sem rede, trocar e apagar.
- Confirmar em `GET https://api.cursor.com/v1/me` com `Authorization: Bearer` antes de gravar ou trocar.
- Guardar a chave fora do repositório, com nome (`apiKeyName`) e e-mail (`userEmail`) quando a conta devolver.
- Sem chave gravada, o processo recusa começar uma run local.

**Non-Goals:**

- Criar a run, o segredo do celular ou o túnel.
- `cursor-sdk` e biblioteca nova.
- Cifrar com cofre do sistema. O caderno não pede isso. O arquivo fica fora do git, com permissão só do usuário.
- Ecoar a chave no HTML. O valor que o desenho mostra no campo recusado é o nome do estado, não a chave de volta.

## Decisions

1. O domínio guarda só se há chave e o nome e o e-mail visíveis. Não guarda o segredo, não abre socket e não chama a conta. Quem decide se uma run local pode começar é esse estado: sem registro, não começa.
2. O caso de uso recebe o segredo, chama um confirmador injetado e só então pede ao domínio para lembrar ou esquecer. Trocar confirma a nova antes de substituir. Falha deixa o registro anterior.
3. O confirmador de produção usa a stdlib contra `GET /v1/me`. `200` traz `apiKeyName` e, se vier, `userEmail`. `401` é chave recusada. `403` é falta de permissão. Falha de rede, tempo esgotado ou outro status não grava. O teste troca o confirmador e não sai da máquina.
4. O arquivo fica ao lado da lista de pastas, em `platform-key.json`, modo `0600`. Não entra no git. A página e o log não leem esse segredo de volta. O processo não consulta `CURSOR_API_KEY`.
5. A página segue o desenho e o `base.css` já servido. `GET /chave` mostra o estado. `POST /chave` grava ou troca. `POST /chave/apagar` remove. Os diálogos de trocar e apagar abrem por `GET` com a ação, no mesmo padrão da retirada de pasta. O botão passa a ocupado no envio, no próprio documento, e a chave só existe depois da resposta.
6. Campo vazio não chama a conta e não altera o arquivo.

## Risks / Trade-offs

- [O arquivo da chave é texto no disco do usuário] → Fica fora do repositório, com modo `0600`, e não volta na resposta. Cofre do sistema ficaria para outro ADR.
- [A conta muda o formato de `/v1/me`] → Sem `apiKeyName` em `200`, nada é gravado e a página diz que não houve confirmação.
- [O desenho mostra um valor no campo recusado] → A resposta deixa o campo vazio para o segredo não voltar. A frase de erro continua.
- [A run ainda não existe] → O portão fica no domínio e a página vazia diz que a run local não começa. A change da run é quem o consulta.
