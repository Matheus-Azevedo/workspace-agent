# Requisitos

**Data:** 2026-12-01  
**Estado:** primeiro corte

O app que consome este processo está no projeto irmão `cloud-agent`. Aqui o comportamento é o do processo.

## Funcionais

### RF-001 — Subir e encerrar

A pessoa sobe o processo nesta máquina e o encerra. Ao subir, a janela abre sem barra de endereço e sem abas do navegador. A janela tem Configurações e Logs. Em Configurações, a aba Área de trabalho tem o botão Instalar: verifica e instala o que este computador precisa para abrir esta cópia e grava o lançador na área de trabalho e no menu de aplicações. A primeira instalação é `scripts/instalar`, no terminal. Fechar essa janela encerra o processo. Enquanto está no ar, o computador precisa continuar ligado.

### RF-002 — Pastas cadastradas

A lista fica neste processo. O cadastro e a retirada acontecem na aba Pastas da janela. A pessoa escolhe o diretório neste computador. O app só lê a lista, para abrir uma run.

Cada item tem nome único e caminho absoluto desta máquina. O caminho precisa existir e ser uma pasta. Nome repetido ou caminho ausente é recusado, e a lista não muda. Um agente só abre com um caminho que já está na lista.

### RF-003 — Agente novo

A pessoa escolhe uma pasta e manda um prompt. O processo cria um agente do SDK com runtime local e `cwd` nesse caminho. A run lê o disco, inclusive arquivo modificado e ainda não commitado.

### RF-004 — Acompanhar

Enquanto o cliente está ligado, o processo entrega o texto do assistente e cada ferramenta numa linha, com o estado da run.

### RF-005 — Continuação e cancelamento

Uma continuação entra no mesmo agente. Cancelar termina a run ativa. A run cancelada não retoma.

### RF-006 — Segredo

Pedido sem o segredo deste processo é recusado. O segredo não é a chave da plataforma.

A aba App mostra o segredo gerado aqui e o endereço em que o celular alcança esta máquina na rede da casa. A pessoa copia o segredo. Ela não digita um segredo inventado. Gerar outro invalida o anterior na hora. As pastas e a chave continuam.

### RF-007 — Chave na janela

A pessoa grava a chave da plataforma na aba Conta. Antes de guardar, o processo confirma a chave na conta. Com sucesso, guarda o nome da chave e, quando a resposta trouxer, o e-mail, esvazia o campo e não mostra a chave de novo. `401` não grava e diz que a chave não serve. `403` não grava e diz que a chave não tem permissão. Sem rede, nada muda.

Trocar valida a nova e só então substitui a antiga. Apagar remove a chave deste computador. Sem chave gravada, uma run local não começa. A chave da nuvem, no app, é outra e não entra aqui. Depois que a conta responde, a mesma seção lista os modelos e os pontos dessa conta, com Auto e um botão para atualizar a lista. A run local usa a escolha. Sem conta, a lista não aparece.

### RF-008 — Túnel de saída

A pessoa liga e desliga o túnel na aba App. Ele começa desligado. Ao ligar, o processo abre uma ligação para fora e a mantém. A aba mostra o endereço por onde o celular alcança esta máquina de qualquer rede, inclusive o 5G. A pessoa copia esse endereço para o app. O segredo é o da página Celular.

Desligar fecha o caminho de fora. Encerrar o processo também. Em casa, o endereço da seção Cabo e Wi-Fi segue enquanto o processo estiver no ar. Se a ligação de saída cair, a aba diz isso e o endereço de fora deixa de valer.

A pessoa não cria conta e não abre porta no roteador. A aba App confere se o `cloudflared` está instalado. Se não estiver, pergunta e, com confirmação, instala o binário oficial em `~/.local/bin`. A ferramenta do ponto do meio obedece ao [ADR-003](adr/ADR-003-tunel-de-saida.md). A run continua neste disco.

### RF-009 — Logs da janela

A aba Logs lista o que o processo fez, o mais recente primeiro, e acrescenta a linha quando o registro chega, sem recarregar a página. Cada ação concluída e cada falha entram, com o retorno. Quando a run responde, a resposta e o retorno da ferramenta entram nessa lista. Erro fica marcado. A lista não traz a chave, o segredo, a URL pública do túnel nem o texto do prompt.

## Não funcionais

### RNF-001 — Chave na máquina

A chave fica neste processo, gravada pela aba Conta. Não entra em resposta, log, repositório nem no cliente. O processo não pede que a pessoa exporte `CURSOR_API_KEY` no ambiente.

### RNF-002 — Bridge em loopback

A bridge do SDK escuta em `127.0.0.1`. Em casa, o cliente alcança o processo pelo endereço da seção Cabo e Wi-Fi da aba App. Fora de casa, alcança pelo endereço de fora da mesma aba, com o túnel ligado.

### RNF-003 — Conversa do editor

Este processo não lê nem retoma a conversa já aberta no Grok Build. Não implementa Remote Control.

### RNF-004 — Log

A escuta da casa registra método, caminho e status. A aba Logs registra a ação e a falha. Nenhum dos dois traz chave, segredo, token da bridge, URL pública do túnel nem o texto do prompt.
