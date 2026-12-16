# Alterações durante a construção

A change foi proposta em 2026-12-16, sem código.

## 2026-12-16 — Perguntas abertas respondidas (task 0.5)

- **Guia.** Continua no ar depois que a última janela fecha, como a D7 já propunha. «Encerrar o guia» e «Subir com a sessão» (desligado no começo) ficam no Início.
- **Migração (D14).** Nenhum espaço nasce sozinho. Na primeira subida, os arquivos antigos vão para `migracao-<data>/`, junto com um `indice.json` dos pares (conta, pasta) que têm conversas. O Início mostra «Dados da versão anterior» com Criar espaço, e um espaço criado com a conta e o diretório de um par recebe as conversas desse par. Os servidores MCP, plugins e tokens da conta são copiados. O `editor/` antigo vai para o primeiro espaço criado. «Descartar dados antigos» pede confirmação. Saíram a proposta automática por conta e a tela de revisão. O requisito «Migração sem perda», as tasks 4.1–4.5, os testes (`tests/test_migracao.py`) e a variante 14 de `docs/design/inicio.html` mudaram junto.
- **Celular (D11).** Saiu o «espaço do celular».
  - O app lista as conversas de todos os espaços, abas abertas e histórico, agrupadas por espaço.
  - Um chat novo aberto pelo app nasce no espaço escolhido e aparece no histórico dele.
  - Cada runtime guarda a lista de modelos em `modelos.json`, e `GET /modelos` responde no guia com a união dessas listas.
  - `POST /modelos` grava a escolha do celular no guia, sem mudar o `model.json` do editor.
  - Um chat novo usa a escolha do celular se o espaço tem o modelo; senão, a escolha do espaço.
  - Um chat existente usa o modelo gravado na conversa.
  - Vale para qualquer espaço, Cursor ou Claude.
  - Motivo: o Android carrega a lista e grava a escolha antes de a pessoa escolher a pasta (`cloud-agent/.../application/OpenFolders.kt`), e não pode mudar.
  - Mudaram junto o requisito «Modelo da conta» (MODIFIED), o «Modelo do chat aberto pelo celular» (ADDED), as «Conversas de todos os espaços» do guia, as tasks 3.3, 3.6, 3.10 e 3.11, e os testes.
- **Caderno.** O ADR-006 ganhou o item 11. RF-010 e RF-011 em `02-requisitos.md`, o Guia em `03-arquitetura-e-stack.md`, a tabela de arquivos em `01-visao-e-escopo.md` e a `CONVENCOES-APP.md` foram alinhados.
- A `claude-na-run` (#22) foi revista para vir depois desta change e segue a mesma regra de modelos. Ver o `alteracoes.md` dela.
