# Requisitos

**Data:** 2026-12-01  
**Atualizado:** 2026-12-20  
**Estado:** primeiro corte; espaços decididos no [ADR-006](adr/ADR-006-espacos.md), a implementar na change `espacos`

O app que consome este processo está no projeto irmão `cloud-agent`. Aqui o comportamento é o do processo.

Até a change `espacos`, o código é uma cópia com uma janela, em que a pessoa troca a pasta e a conta por dentro. Os requisitos abaixo já descrevem os espaços do [ADR-006](adr/ADR-006-espacos.md). O contrato com o celular não muda.

## Funcionais

### RF-001 — Subir e encerrar

O atalho geral `workspace-agent` abre o Início. O atalho de um espaço abre aquele espaço. Abrir um espaço sobe a janela Code-OSS e o runtime dele juntos. A janela tem Configurações e Logs. Abrir um espaço que já está aberto traz a janela dele para a frente e não sobe outro runtime. Fechar a janela de um espaço encerra só aquele runtime. Se uma run dele ainda trabalha, o runtime segue sem janela até ela terminar. Os outros espaços e o guia continuam.

O guia sobe com o primeiro Início ou espaço aberto e continua no ar depois que a última janela fecha. Encerrar o guia fica no Início. Subir com a sessão é uma opção do Início, desligada no começo. O Início tem o botão Instalar: verifica e instala o que este computador precisa e grava o lançador geral na área de trabalho e no menu de aplicações. A primeira instalação é `scripts/instalar`, no terminal. Enquanto o guia está no ar, o computador precisa continuar ligado.

### RF-002 — Diretórios do espaço

Os diretórios pertencem a um espaço. A pessoa os escolhe neste computador ao criar o espaço, no Início, e os edita no Início. A janela do espaço não tem aba Pastas nem troca de pasta. O primeiro diretório é a raiz principal.

Cada diretório tem nome único dentro do espaço e caminho absoluto desta máquina. O caminho precisa existir e ser uma pasta. Nome repetido, caminho relativo ou caminho ausente é recusado, e o espaço não muda. Um espaço tem pelo menos um diretório. O mesmo diretório pode estar em mais de um espaço. Retirar não apaga o diretório no disco.

O app lê a lista de espaços como a lista de pastas: o nome é o do espaço e o caminho é o da raiz principal. Um agente só abre num espaço que está na lista.

### RF-003 — Agente novo

A pessoa escolhe um espaço e manda um prompt. O runtime desse espaço cria um agente do SDK com runtime local, `cwd` na raiz principal e `dirs` nos outros diretórios do espaço, na conta do espaço. A run lê o disco, inclusive arquivo modificado e ainda não commitado. Se o espaço estiver fechado, o guia sobe o runtime dele sem janela.

### RF-004 — Acompanhar

Enquanto o cliente está ligado, o processo entrega o texto do assistente e cada ferramenta numa linha, com o estado da run.

Falha não some em silêncio. A run que termina em erro deixa no fio uma linha com o motivo do SDK (`error_message`, `error_code`, `request_id`), gravada com a conversa. Chave recusada, limite de uso (com o tempo de espera quando o SDK o dá), agente ocupado, falha de rede e prazo esgotado têm cada um a sua mensagem; «A run não começou.» fica para o que não cabe nesses tipos. Toda chamada ao SDK tem prazo, e uma bridge pendurada não trava as outras conversas nem o Parar. A bridge que morreu é relançada: só `cancel` e a falha antes de a chamada chegar à bridge repetem; `send`, `steer` e `open` tardios não repetem sozinhos. O chat mostra o erro da run como aviso acima do compositor, com «Tentar de novo» e «Copiar pedido»; quando a extensão não alcança o processo, mostra «Reconectando…» no fio e, depois de falhas repetidas, o aviso «Falha de conexão». O envio que não chegou devolve o texto ao compositor. Os prazos da extensão são maiores que os do backend para a mesma operação. Disco cheio ao gravar conversas não derruba o chat: o erro vai ao log e a rodada seguinte grava de novo.

A run que pergunta com alternativas espera sem prazo. A pergunta é a mesma no chat do editor e no celular, que a lê e responde em `/runs/{agentId}/pergunta`. Vale a primeira resposta.

### RF-005 — Continuação e cancelamento

Uma continuação entra no mesmo agente. Cancelar termina a run ativa, e só vale depois de o SDK confirmar o término: sem confirmação no prazo a resposta é 504 e a run continua em curso, podendo ser cancelada de novo. Cancelar descarta a fila «Na fila» da conversa e diz isso no fio. A run cancelada não retoma.

### RF-006 — Segredo

Pedido sem o segredo deste processo é recusado. O segredo não é a chave da plataforma. No Wi-Fi, o app só manda o segredo por HTTPS, depois de o computador provar que o conhece ([ADR-009](adr/ADR-009-wifi-cifrado.md)).

O segredo é do guia, um por máquina, e vale para todos os espaços. A seção Celular do Início mostra o segredo e o endereço em que o celular alcança esta máquina na rede da casa. A pessoa copia o segredo. Ela não digita um segredo inventado. Gerar outro invalida o anterior na hora. Os espaços, as contas e as chaves continuam.

### RF-007 — Contas e chave

As contas são da máquina e ficam em Contas, no Início. A pessoa adiciona uma conta com a chave da plataforma. Antes de guardar, o processo confirma a chave na conta. Com sucesso, guarda o nome da chave e, quando a resposta trouxer, o e-mail, esvazia o campo e não mostra a chave de novo. `401` não grava e diz que a chave não serve. `403` não grava e diz que a chave não tem permissão. Sem rede, nada muda. Vários espaços podem usar a mesma conta. Novo espaço pode adicionar uma conta sem sair do formulário.

A conta de um espaço é fixa. A aba Detalhes do espaço mostra essa conta e o consumo do período. Ali, Trocar renova a chave da mesma conta: valida a nova, confere que é da mesma conta e só então substitui a antiga. Uma chave de outra conta é recusada. Apagar a conta fica no Início: remove a chave e o perfil do navegador deste computador e mostra antes os espaços que a usam. Esses espaços ficam no disco, sem conta, e não abrem run até receberem uma conta. Sem chave, uma run local não começa. A chave da nuvem, no app, é outra e não entra aqui. A run local usa o modelo escolhido no espaço.

### RF-008 — Túnel de saída

O túnel é um só por máquina e é do guia. A pessoa liga e desliga o túnel na seção Celular do Início. Ele começa desligado. Ao ligar, o processo abre uma ligação para fora e a mantém. A seção mostra o endereço por onde o celular alcança esta máquina de qualquer rede, inclusive o 5G. A pessoa copia esse endereço para o app. O segredo é o da seção Celular.

Desligar fecha o caminho de fora. Encerrar o guia também. Fechar a janela de um espaço não desliga o túnel. Em casa, o endereço da seção Cabo e Wi-Fi segue enquanto o guia estiver no ar. Se a ligação de saída cair, a seção diz isso e o endereço de fora deixa de valer.

A pessoa não cria conta e não abre porta no roteador. A seção Celular confere se o `cloudflared` está instalado. Se não estiver, pergunta e, com confirmação, instala o binário oficial em `~/.local/bin`. A ferramenta do ponto do meio obedece ao [ADR-003](adr/ADR-003-tunel-de-saida.md). A run continua neste disco.

### RF-009 — Logs da janela

A aba Logs de um espaço lista o que o runtime desse espaço fez, o mais recente primeiro, e acrescenta a linha quando o registro chega, sem recarregar a página. Cada ação concluída e cada falha entram, com o retorno. Quando a run responde, a resposta e o retorno da ferramenta entram nessa lista. Erro fica marcado. A lista não traz a chave, o segredo, a URL pública do túnel nem o texto do prompt.

### RF-010 — Espaços

Um espaço tem id, nome, uma conta e um ou mais diretórios. O atalho geral `workspace-agent` abre o Início, um modal que lista os espaços e oferece Abrir, Novo, Editar diretórios, Recriar atalho e Apagar espaço. Novo pede nome, conta e diretórios. Nome vazio ou repetido é recusado. Criar espaço grava o espaço e, na mesma ação, um lançador daquele espaço na área de trabalho e no menu de aplicações, com o nome do espaço. Esse lançador abre o editor direto no espaço, sem passar pelo Início. Recriar atalho grava de novo o lançador que a pessoa apagou. A janela de um espaço mostra o nome dele e a cor dele na barra de título. Apagar espaço remove os dados dele neste computador e o lançador, e não apaga diretório nem conta. Todo espaço criado aparece no celular na lista seguinte.

Na primeira subida depois de `espacos`, nenhum espaço nasce sozinho. O Início mostra os pares de conta e pasta que já têm conversas, e cada espaço que a pessoa cria com aquela conta e aquele diretório recebe essas conversas e uma cópia dos servidores MCP, plugins e tokens da conta. Os arquivos antigos ficam guardados até a pessoa descartar.

### RF-011 — Guia e espaço fechado

O guia escuta a casa e atende o celular por todos os espaços, com o mesmo contrato. A lista de conversas junta as conversas de todos os espaços, abertos e fechados, agrupadas por espaço. Um chat novo aberto pelo celular nasce no espaço escolhido. A lista de modelos do celular é a união dos espaços; a escolha do celular vale para chat novo, e um chat existente continua com o modelo dele. Um pedido num espaço fechado sobe o runtime dele sem janela. Esse runtime desce depois de dez minutos sem pedido e sem run em curso. Uma run em curso não é interrompida porque a janela fechou.

## Não funcionais

### RNF-001 — Chave na máquina

A chave fica nesta máquina, gravada em Contas, no Início, e só o runtime do espaço que usa a conta a lê. Não entra em resposta, log, repositório nem no cliente. O processo não pede que a pessoa exporte `CURSOR_API_KEY` no ambiente.

### RNF-002 — Bridge em loopback

A bridge do SDK escuta em `127.0.0.1`. Em casa, o cliente alcança o guia pelo endereço da seção Cabo e Wi-Fi do Início. Fora de casa, alcança pelo endereço de fora da mesma seção, com o túnel ligado. O runtime de cada espaço escuta só em `127.0.0.1`.

### RNF-003 — Conversa do editor

Este processo não lê nem retoma a conversa já aberta no Cursor. Não implementa Remote Control.

**Emenda ([ADR-007](adr/ADR-007-extensao-claude.md)):** só no espaço `claude-extension`, o runtime lê, sem escrever, os `*.jsonl` de sessão da extensão do Claude em `<pasta da conta>/projects/`, do diretório do espaço, para o celular listar e ler a conversa (só leitura, `409` ao criar, mandar ou cancelar). Não lê credencial.

**Emenda ([ADR-011](adr/ADR-011-claude-pelo-celular.md)):** com «Claude pelo celular» ligado, o celular também cria, continua, responde, permite e para nesse espaço. Quem escreve a sessão continua sendo o Claude da extensão. Vem desligado.

### RNF-004 — Log

A escuta da casa do guia registra método, caminho e status. A aba Logs registra a ação e a falha. Nenhum dos dois traz chave, segredo, token da bridge, URL pública do túnel nem o texto do prompt. A mensagem de erro da run sai cortada e sem a chave nem o último prompt. Falha de escrita ao gravar conversas entra no log só com o tipo do erro, sem o conteúdo.

### RNF-005 — Isolamento entre espaços

Um espaço não lê as conversas, os servidores MCP, os plugins, os tokens de repositório nem o estado da janela de outro espaço. A run de um espaço chama só os servidores ligados nele, com a conta dele. Os dados de um espaço ficam em `espacos/<id>/`. As contas, os perfis de navegador e as skills da máquina são compartilhados.

### RNF-006 — Credencial interna

O runtime de um espaço escuta só em `127.0.0.1` e recusa pedido sem a credencial interna, salvo o retorno do login MCP, conferido pelo `state`. O guia não lê a chave da plataforma. O segredo do celular não chega ao runtime do espaço. A credencial interna não vai ao celular, à tela nem ao log.
