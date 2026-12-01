<!-- github-issue: Matheus-Azevedo/workspace-agent#2 -->

## 1. Pacote e domínio

- [x] 1.1 Criar `pyproject.toml` e o pacote `src/workspace_agent/`, sem `cursor-sdk`. Cobre o requisito Processo escuta só em loopback.
- [x] 1.2 Registrar no domínio se o processo está no ar ou parado, sem socket. Cobre o requisito Domínio não abre socket, com o teste do cenário Subida no domínio.

## 2. Escuta

- [x] 2.1 Servir em `127.0.0.1`, na porta que o sistema entregar. Cobre o requisito Processo escuta só em loopback, com o teste do cenário Endereço de escuta.
- [x] 2.2 Responder `GET /` com o nome `workspace-agent` e sem campo de pasta, chave ou segredo. Cobre o requisito Página identifica o processo, com o teste do cenário Leitura da raiz.
- [x] 2.3 Encerrar e fechar a escuta. Cobre o requisito Encerrar para de escutar, com o teste do cenário Processo encerrado.

## 3. Janela

- [x] 3.1 Abrir o Chrome ou o Edge com `--app` no endereço desta subida. Cobre o requisito Janela sem barra de endereço, com o teste do cenário Motor presente.
- [x] 3.2 Seguir no ar quando os dois motores faltarem. Cobre o mesmo requisito, com o teste do cenário Motor ausente.
