## Context

A fundação escuta em `127.0.0.1` e abre a janela `--app`. `GET /` só diz que o processo está no ar e a spec `processo` proíbe oferecer pasta. O caderno (RF-002) e o desenho `docs/design/pastas.html` já descrevem a lista, a escolha, a recusa e a retirada. ADR-001, ADR-002 e ADR-003 seguem: sem SDK, sem escuta fora de loopback e sem segredo nesta página.

## Goals / Non-Goals

**Goals:**

- Casos de uso listar, escolher, cadastrar e retirar, um por ação.
- A página local mostra a lista, o vazio, o cadastro depois da escolha, a recusa e a confirmação de retirada, com a tela e o CSS do desenho.
- A lista gravada neste computador volta no arranque seguinte.
- Testes com pytest, seletor falso e diretório temporário. Sem rede e sem chave.

**Non-Goals:**

- Páginas Chave, Celular e Túnel.
- O app ler a lista, o `cursor-sdk` e a run.
- Apagar o diretório no disco.

## Decisions

1. O domínio guarda nome e caminho e recusa nome vazio, nome repetido e caminho que não é absoluto. Ele não abre socket, não chama o SDK, não lê segredo e não consulta o disco. Quem olha se o caminho é diretório é o caso de uso, com uma função injetada. Sem essa função no domínio, o teste da recusa não precisa de arquivo real.
2. O arquivo da lista é JSON em `{XDG_DATA_HOME ou ~/.local/share}/workspace-agent/folders.json`, ao lado do perfil da janela, não dentro dele. O formato é `{"folders":[{"name","path"}]}`. A gravação troca o arquivo por outro já escrito. O arquivo não leva chave nem segredo. A alternativa de só memória perde a lista ao encerrar, e o caderno manda guardar.
3. A escolha não usa o seletor de arquivo do navegador: ele não entrega o caminho absoluto desta máquina. O caso de uso lança `zenity --file-selection --directory` e, se faltar, `kdialog --getexistingdirectory`. O lançador é injetado, no mesmo espírito da janela. Cancelar ou faltar os dois deixa a lista como está e não abre o cadastro. Sem biblioteca nova.
4. O nome sugerido é o último segmento do caminho. A pessoa edita antes de cadastrar. A comparação é o texto sem espaço nas pontas, com diferença de maiúsculas. O mesmo caminho pode ter outro nome; o RF-002 só exige nome único.
5. A página continua em `GET /`, servida pela escuta que já existe, e usa a `div.screen` de `docs/design/pastas.html`. `GET /base.css` entrega `docs/design/base.css` mais a regra que faz a tela ocupar a janela. O catálogo de variantes desse arquivo não entra na janela. `POST /pastas/escolher` chama o seletor e guarda a escolha na memória desta subida. `POST /pastas` cadastra `nome` e `caminho`. `POST /pastas/retirar` só corre depois da confirmação. Recusa responde a mesma página com «Nada foi gravado.» e, no nome repetido, com «Já existe uma pasta com esse nome.». A barra mostra Pastas, Chave, Celular e Túnel, e Retirar é o botão do desenho. Não há campo de chave da plataforma nem de segredo. As páginas dessas abas ficam nas changes seguintes. O estado Gravando não aparece, porque o cadastro termina na mesma resposta.
6. O teste troca o seletor por um gravador e aponta o JSON para um diretório temporário. Nenhum teste abre diálogo nem navegador.

## Risks / Trade-offs

- [Sem zenity e sem kdialog] → A página diz que o seletor não abriu e a lista não muda. O cadastro manual do caminho fica de fora, porque o desenho marca o caminho como escolhido no computador.
- [A escolha fica na memória desta subida] → Outro arranque não reabre o diálogo. A lista já gravada continua no JSON.
- [`GET /` deixa de ser só o aviso] → A spec `processo` muda neste ponto. A escuta e a janela `--app` permanecem.
