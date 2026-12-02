<!-- github-issue: Matheus-Azevedo/workspace-agent#5 -->

## 1. Caso de uso

- [x] 1.1 Gerar, gravar e trocar o segredo fora do domínio, em arquivo com permissão só do usuário. Cobre o requisito Domínio não vê o segredo, com o teste do cenário Gerar não passa pelo domínio, e o requisito Segredo gerado aqui, no que toca o arquivo.

## 2. Escuta da casa

- [x] 2.1 Aceitar só o segredo atual, responder 401 ou 204, e registrar método, caminho e status sem o segredo. Cobre o requisito Pedido sem segredo é recusado, com os testes dos cenários Sem credencial, Credencial errada, Credencial certa e Log sem segredo.
- [x] 2.2 Subir essa escuta junto com a janela e fechá-la ao encerrar. Cobre o requisito Endereço da casa no cenário Sem endereço e, na spec processo, os requisitos Janela escuta em loopback e Encerrar para de escutar.

## 3. Página

- [x] 3.1 Servir `GET /celular` com o segredo só de leitura, a frase de que não é a chave da plataforma, o endereço da casa e a ação de copiar. Cobre os requisitos Segredo gerado aqui e Endereço da casa, com os testes dos cenários Primeira leitura e Escuta no ar.
- [x] 3.2 Pedir confirmação, cancelar e gerar outro sem mexer em pastas nem na chave. O botão fica ocupado no envio. Cobre os requisitos Copiar e confirmar e Gerar outro invalida o anterior, com os testes dos cenários Pedido de confirmação, Cancelar, Novo segredo e Botão ocupado.
