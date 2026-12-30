# workspace-agent

[![Verificar](https://github.com/Matheus-Azevedo/workspace-agent/actions/workflows/verificar.yml/badge.svg)](https://github.com/Matheus-Azevedo/workspace-agent/actions/workflows/verificar.yml)
[![Licença](https://img.shields.io/badge/licença-Apache--2.0-blue)](LICENSE)

Um editor de código com agentes de IA que roda no seu computador e que você também comanda pelo celular.

![Tela Início, com três espaços de exemplo](docs/imagens/inicio.png)

Cada projeto vira um **espaço**: uma janela do editor com a própria conta, os próprios diretórios e as próprias conversas. O agente trabalha nos arquivos que estão no seu disco, inclusive nos que você ainda não commitou. Longe da mesa, o [app Android](https://github.com/Matheus-Azevedo/cloud-agent) abre uma conversa num espaço, acompanha a resposta, responde às perguntas do agente e manda parar.

> **Projeto pessoal e não oficial.** Não tem vínculo com a Cursor (Anysphere), a Anthropic, a Microsoft, o Google nem a Cloudflare. Cursor, Claude e VS Code são marcas dos seus donos.

## O que ele faz

- **Espaços isolados.** Conta, diretórios, conversas, servidores MCP, plugins e skills de um espaço não aparecem no outro.
- **Dois tipos de espaço.** No _Cursor_, o chat é deste projeto e usa o `cursor-sdk` com a sua chave. No _Claude_, o chat é a extensão oficial Claude Code, com o login feito nela.
- **Editor completo.** É o Code-OSS, a base aberta do VS Code, com Git, terminal, busca e extensões do Open VSX.
- **Celular por três caminhos.** Cabo USB, Wi-Fi cifrado ou um túnel para usar fora de casa.
- **Início.** A tela que cria e abre espaços, guarda as contas, conecta o celular e mostra os pedidos que chegam à API.

## Antes de instalar

| Precisa de                 | Observação                                                                                             |
| -------------------------- | ------------------------------------------------------------------------------------------------------ |
| Linux de 64 bits           | Usado no Ubuntu 24.04. Não há versão para Windows nem macOS. Compilar pelo código pede também o `apt`. |
| Python 3.11.4 ou mais novo | E o `curl`, para baixar.                                                                               |
| 3,5 GB livres              | Para a versão pronta. Compilar pelo código pede cerca de 5 GB.                                         |
| Uma conta do Cursor        | Com chave de API (`crsr_…`), para os espaços Cursor. As runs gastam o limite dessa conta.              |
| Ou uma conta do Claude     | Para os espaços Claude. O login é feito na extensão; este projeto não vê nem guarda essa credencial.   |
| Um Android 8 ou mais novo  | Só para usar pelo celular.                                                                             |

## Instalar e abrir

```sh
curl -fLO https://github.com/Matheus-Azevedo/workspace-agent/releases/latest/download/instalar-pronto
bash instalar-pronto
```

O script baixa a última [versão publicada](https://github.com/Matheus-Azevedo/workspace-agent/releases), com cerca de 310 MB, confere o arquivo com o resumo publicado e instala em `~/.local/share/workspace-agent`. Rode sem `sudo`: a senha de administrador só é pedida para liberar a sandbox do editor, quando o sistema exige. As próximas versões chegam pelo Início, na página **Atualizações**.

No fim, um atalho aparece na área de trabalho e no menu. No Início, crie uma conta em **Contas**, depois um espaço em **Novo espaço**. Para o celular, siga a página **Celular**.

Se a janela não abrir, o motivo fica em `~/.local/share/workspace-agent/abrir-janela.log`.

### Pelo código

Para mexer no projeto, ou para compilar o editor você mesmo:

```sh
git clone https://github.com/Matheus-Azevedo/workspace-agent.git
cd workspace-agent
scripts/instalar
scripts/abrir-janela
```

O `scripts/instalar` confere cada passo e só faz o que falta, então pode ser repetido. O editor é montado em `.editor/`, dentro da pasta do projeto, e a primeira vez demora. A senha de administrador só é pedida para pacotes do sistema que faltem e para a sandbox. `scripts/instalar --verificar` mostra o estado sem mudar nada.

## O que sai do seu computador

- **O pedido e o que o agente lê** vão para o Cursor ou para a Anthropic, conforme o espaço, como em qualquer agente de código.
- **O ditado** manda o áudio para o serviço de fala do Google. Só acontece quando você usa o microfone do chat.
- **O túnel**, quando ligado, passa pela Cloudflare, que consegue ver o conteúdo. Começa desligado.
- **Extensões e plugins** são buscados no Open VSX e no marketplace do Cursor.

Este projeto não tem servidor próprio nem coleta uso. A chave da conta fica num arquivo só seu (`0600`) e nunca vai para o celular. O celular entra com um segredo gerado aqui, que você troca quando quiser. Mais em [SECURITY.md](SECURITY.md).

## Limites de hoje

- Está na versão 0.1, usado no dia a dia por uma pessoa. Espere arestas.
- Abra só projetos em que você confia. Na instalação pelo código, o editor ainda roda em modo de desenvolvimento.
- No Ubuntu, a sandbox do editor depende de um perfil que o instalador grava com a sua senha. Sem ele, o editor pode abrir sem a sandbox.
- Parte das telas do Cursor (consumo e marketplace) usa rotas que a Cursor não documenta. Podem parar de funcionar sem aviso.
- No celular, a conversa de um espaço Claude vem só de leitura. Para enviar, responder, permitir e parar pelo celular, ligue «Claude pelo celular» na página Celular do Início e leia o aviso. A função é experimental.
- A interface e os documentos estão em português.

## Como as partes se ligam

```
celular ──(cabo, Wi-Fi ou túnel)──► guia ──► runtime do espaço ──► agente
                                     ▲              ▲
                                  Início      janela do editor
```

| Repositório                                                     | O que é                                             |
| --------------------------------------------------------------- | --------------------------------------------------- |
| `workspace-agent` (este)                                        | O guia, o runtime de cada espaço, o chat e as telas |
| [`cloud-agent`](https://github.com/Matheus-Azevedo/cloud-agent) | O app Android                                       |

O editor é o VS Code oficial, na versão indicada em [`editor/VERSAO`](editor/VERSAO), com as mudanças guardadas em [`editor/`](editor/). O instalador baixa um, aplica as outras e compila.

O **guia** é um por máquina: atende o celular na porta 8765 e encaminha ao espaço certo. Cada espaço tem um **runtime**, que conversa com o agente. O desenho completo está em [Arquitetura](docs/03-arquitetura-e-stack.md) e as decisões em [docs/adr](docs/adr/).

## Desenvolver

```sh
.venv/bin/python -m pip install -e ".[test]"
.venv/bin/python -m pytest
npm ci && npm run lint
```

Os testes não usam rede nem gastam conta. Comece por [CONTRIBUTING.md](CONTRIBUTING.md). O caderno do projeto está em [docs/](docs/README.md).

## In English

An unofficial, personal project: a code editor with AI agents that runs on your Linux computer and that you can also drive from an Android phone. Each project is a _space_ with its own account, folders and conversations. Spaces use either the Cursor SDK, with your own API key, or the official Claude Code extension. It needs 64-bit Linux, Python 3.11.4+, `curl` and 3.5 GB of free space. Download `instalar-pronto` from the [latest release](https://github.com/Matheus-Azevedo/workspace-agent/releases/latest) and run `bash instalar-pronto`. To build it yourself, including the editor (official VS Code sources plus a small set of patches), clone the repository and run `scripts/instalar`. The interface and documentation are in Portuguese. Open only projects you trust.

## Licença

[Apache-2.0](LICENSE). Os temas e os trechos do editor que vêm do VS Code são MIT; ver [NOTICE](NOTICE).
