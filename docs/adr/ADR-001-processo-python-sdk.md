# ADR-001 — Processo Python e SDK local

**Estado:** aceite  
**Data:** 2026-12-01  
**Atualizado:** 2026-12-16

## Contexto

A run na pasta desta máquina precisa do runtime local do SDK oficial. O cliente é o app em `cloud-agent`, noutro repositório. Os dois andam juntos e não compartilham o mesmo git.

## Decisão

1. Este repositório é o `workspace-agent`: um processo Python com `cursor-sdk`.
2. Quem dirige a run é o app. Este processo abre o Code-OSS como janela, com `--user-data-dir` em `editor/` dentro do diretório desta cópia, e carrega a extensão da casca. O código do workbench é o clone de `microsoft/vscode` em `Remote-Agent/code-oss`. O executável procurado continua `code-oss`. A barra de título desse código mostra `workspace-agent`, a pasta e a busca. Minimizar deixa o processo no ar. Fechar grava o diretório e encerra o processo. O celular continua cliente da mesma API. Configurações fica no último ícone da faixa. `GET /` não é a tela do produto. Auto é o modelo padrão. A chave, o segredo, a URL do túnel e o prompt não entram no log. O atalho abre esta cópia do projeto.
3. O agente nasce com runtime `local` e `cwd` numa pasta cadastrada.
4. A change `fundacao` deste repositório não espera a do app.

A embalagem no código está no [ADR-004](ADR-004-aplicativo-unico.md): a janela e o runtime sobem e encerram juntos. O SDK, o runtime local e a API do celular continuam os desta decisão.

O [ADR-006](ADR-006-espacos.md) ajusta os itens 2 e 3: o `--user-data-dir` passa a ser o `editor/` de cada espaço, em `espacos/<id>/editor/`, e o agente nasce com `cwd` na raiz principal do espaço e `dirs` nos outros diretórios dele. A barra de título mostra o nome do espaço no lugar da pasta.

## Consequências

- O computador fica ligado enquanto o processo atende o app.
- Arquivo ainda não commitado entra na run porque o `cwd` é o disco daqui.
- Cloud runtime do SDK fica fora. A nuvem é o `cloud-agent`, pela Cloud Agents API.

## Referências

- [03 — arquitetura](../03-arquitetura-e-stack.md)
- [ADR-002](ADR-002-rede-e-segredo.md)
