## Why

A janela separa pastas, chave, celular e túnel em quatro abas, e a lista de pastas cresce no meio do que se configura uma vez. Não há um lugar para ver o que o processo fez nem quando algo falhou.

## What Changes

- A janela passa a ter duas abas: Configurações e Logs.
- Configurações reúne chave, celular, túnel, o atalho da área de trabalho e, por último, a lista de pastas. Os blocos usam o mesmo ritmo visual.
- Cada ação da janela e cada falha visível grava uma linha no log. Erro fica marcado. A chave, o segredo, o endereço do túnel e o texto do prompt não entram nessa linha.
- **BREAKING:** `GET /` deixa de ser só a lista de pastas. A página mostra as quatro configurações e o segredo na seção Celular.

## Capabilities

### New Capabilities

- `logs`: a aba Logs lista o que o processo fez, com o erro distinguível do restante.
- `atalho`: a seção Área de trabalho grava um atalho que abre esta cópia do projeto.
- `modelo`: a seção Chave, depois da conta, lista os modelos e os pontos, com Atualizar.

### Modified Capabilities

- `processo`: a página de loopback identifica as abas Configurações e Logs e deixa de prometer ausência de chave e de segredo na raiz.
- `pastas`: a raiz usa a tela Configurações; a lista de pastas fica no fim; a aba deixa de ser Pastas, Chave, Celular e Túnel.
- `tunel`: a leitura da página de túnel, agora dentro de Configurações, mostra o segredo na seção Celular e continua sem repetir esse segredo na seção Túnel nem gravar a URL pública no log.

## Impact

- `src/workspace_agent/http.py`, um registro de log no caso de uso, `docs/design/` e os testes da janela.
- Sem biblioteca nova. O celular, a run e a escuta da casa continuam como estão.
- Caderno: visão, requisitos, arquitetura e ADR-001 passam a descrever as duas abas.

## Non-goals

- Não mostrar a run nesta janela.
- Não gravar a chave, o segredo, a URL do túnel nem o prompt no log.
- Não mudar a autenticação do celular nem o formato do log técnico da escuta da casa.
