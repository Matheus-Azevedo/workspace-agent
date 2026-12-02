<!-- github-issue: Matheus-Azevedo/workspace-agent#9 -->

## 1. Conferência

- [x] 1.1 Verificar o binário no caso de uso, sem socket e sem entregar o caminho ao domínio. Cobre o requisito Verificar o cloudflared, com os testes dos cenários Binário presente, Binário ausente e Conferência fora do domínio.

## 2. Instalação

- [x] 2.1 Gravar o binário oficial só depois da confirmação, sem executá-lo, e apagar a tentativa quando o download falha ou a arquitetura não tem pacote. Cobre o requisito Instalar só com confirmação, com os testes dos cenários Confirmação grava o binário, Cancelar não baixa, Falha não deixa binário e Arquitetura sem pacote.

## 3. Caderno

- [x] 3.1 Registrar no ADR-003 e no RF-008 que a página confere e, com confirmação, instala o `cloudflared` em `~/.local/bin`, sem conta e sem executar o binário nesse passo.
