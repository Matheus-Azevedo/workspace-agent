<!-- github-issue: Matheus-Azevedo/workspace-agent#6 -->

## 1. Caso de uso

- [x] 1.1 Ligar e desligar o túnel fora do domínio, com abridor injetável e sem gravar credencial. Cobre o requisito Domínio não vê o túnel, com o teste do cenário Ligar não passa pelo domínio.

## 2. Ligação de saída

- [x] 2.1 Apontar o abridor para `127.0.0.1` na porta da escuta da casa e publicar só a URL `https` devolvida. Cobre o requisito Ligar publica o endereço da casa, com o teste do cenário Endereço publicado.
- [x] 2.2 Sem escuta, sem URL ou com queda, apagar o endereço e manter a escuta da casa. Cobre os requisitos Falha não deixa endereço e Queda invalida o endereço, com os testes dos cenários Ligação recusada, Sem escuta da casa e Ligação caiu.
- [x] 2.3 Não escrever a URL no log da casa. Cobre o requisito Log sem credencial do túnel, com o teste do cenário Log intacto.

## 3. Página

- [x] 3.1 Servir `GET /tunel` desligado, sem segredo e sem chave, dizendo que o endereço da página Celular continua. O botão de ligar fica ocupado no envio. Cobre o requisito Túnel começa desligado, com os testes dos cenários Primeira leitura e Botão ocupado.
- [x] 3.2 Pedir confirmação, cancelar e desligar sem fechar a escuta da casa. Cobre o requisito Desligar fecha só o caminho de fora, com os testes dos cenários Pedido de confirmação, Cancelar e Túnel desligado.

## 4. Processo

- [x] 4.1 Encerrar fecha o túnel junto com as duas escutas. Cobre, na spec processo, o requisito Encerrar para de escutar, com o teste do cenário Processo encerrado.
- [x] 4.2 Registrar no ADR-003 que a ferramenta é o quick tunnel do `cloudflared`, sem conta e sem credencial, e que o ponto do meio enxerga o HTTP sem conferir o segredo.
