# Desenho

1. **Um botão para o programa e o editor.** `editor/VERSAO` já amarra a versão do editor à do programa.
2. **Versão publicada, não o `main`.** A página compara a versão instalada com a última do GitHub e mostra as notas dela.
3. **Buscar é automático, instalar não.** Uma busca por dia, que se pode desligar, sem mandar nada que identifique a pessoa ou o computador.
4. **O novo é montado ao lado.** Programa e editor novos ficam prontos em outra pasta. As janelas só fecham na troca, com aviso, e só sem run em curso.
5. **Sempre dá para voltar.** A versão anterior fica guardada até a nova abrir o Início. Se ela não abrir, a anterior volta.
6. **Cópia com trabalho de quem desenvolve não é tocada.** Com mudança não guardada, ou fora de uma versão publicada, a página explica e não oferece o botão.
7. **Extensão do Claude** já se atualiza sozinha; a página só mostra a versão. **App do celular**: mostra a versão do último a conectar.

## Decidido em 30/12/2026

- **Conferência:** o arquivo vem só das versões do nosso repositório, por HTTPS, e tem de bater com o SHA-256 publicado. Isso pega arquivo corrompido ou trocado no caminho. Não protege se a conta do GitHub for invadida; para isso, uma assinatura pode vir depois.
- **Editor:** vem pronto, junto com o programa. Ninguém compila.
- **App do celular:** diz a versão dele em cada pedido, no cabeçalho `User-Agent: cloud-agent/0.1.0`. O guia guarda a última, só de pedido com o segredo certo. Com um app antigo a página mostra «Não informada». A mesma busca diária vê se há versão do app publicada; só então a página Celular mostra o QR code para baixá-lo (change `publicar-app`, no `cloud-agent`).
- **Primeira versão:** `0.1.0`, na hora de divulgar. Antes disso, o teste usa versões de mentira neste computador.

## A ficha da versão

Cada versão publicada traz `versao.json`:

| Campo      | O que é                                    |
| ---------- | ------------------------------------------ |
| `programa` | a versão, igual à da etiqueta (`v0.2.0`)   |
| `editor`   | a versão do VS Code                        |
| `arquivo`  | o nome do arquivo a baixar, na mesma lista |
| `sha256`   | o resumo desse arquivo                     |

## Preparar ao lado

`scripts/empacotar` junta num arquivo o programa do último commit, o editor pronto, a lista das bibliotecas do Python com o resumo de cada uma e o `pip` que as instala. O `pip` vai junto porque no Ubuntu ele depende de um pacote do sistema.

A preparação corre num processo próprio (`machine/prepare.py`): abrir um espaço fecha o Início, e isso não pode parar o download. Ela escreve em `versoes/`, na pasta de dados:

1. **Baixar**, sem passar do tamanho publicado.
2. **Conferir** o SHA-256. Se não bater, o arquivo é apagado sem ser aberto.
3. **Preparar**: extrair, recusando caminho para fora da pasta; instalar as bibliotecas; e ver se o programa e o editor respondem.

A versão só vale com o arquivo `pronta`, o último a ser escrito. Falha ou cancelamento apaga o que ficou pela metade. Medido com o pacote de verdade, sem contar o download: 15 s, 322 MB para baixar e 1,1 GB em disco. As bibliotecas (o `cursor-sdk` é a maior) vêm do PyPI, à parte do pacote.

O editor pronto abre sem o modo de desenvolvimento, e por isso sem portas de depuração.

## Trocar, com volta

`versoes/atual` é um atalho para a pasta da versão em uso, e os ícones e o início com a sessão passam por ele. Trocar é mudar o atalho, de uma vez; cada janela já aberta segue na pasta da versão dela.

A troca (`machine/switch.py`) corre num processo próprio, com o código da versão antiga: fecha o Início e o guia, muda o atalho, abre e espera o Início novo desenhar a página. Se o lançador terminar antes, ou em 90 s nada aparecer, ela derruba o que abriu, volta o atalho e reabre a versão anterior. O Início diz como acabou.

**Os espaços, quem fecha é a pessoa.** O esboço dizia que Reiniciar fecharia todas as janelas. Fechar por fora deixaria uma pergunta «Salvar?» sem resposta em cada janela com arquivo não salvo. Por isso o botão só vale com os espaços fechados, e a página diz quais faltam. O espaço sem janela, que o celular deixou, encerra sozinho se nada o estiver usando.

Ficam no disco a versão nova e a anterior. Toda versão tem de ler os dados que a anterior escreveu, e não pode mudar o formato deles antes de abrir o Início: senão a volta não serviria.

## A ficha na cópia instalada

A mesma ficha fica na raiz de uma cópia instalada. Sem ela, ou com `.git`, a cópia é de desenvolvimento e não tem botão de atualizar.

## Primeira instalação

Quem só quer usar não clona nem compila. Cada versão publicada leva também `instalar-pronto`:

```sh
curl -fLO https://github.com/Matheus-Azevedo/workspace-agent/releases/latest/download/instalar-pronto
bash instalar-pronto
```

Ele baixa a ficha e o pacote, confere o SHA-256, tira do pacote só o `src` e chama `machine/first.py` no Python do sistema. A montagem é a mesma da página Atualizações, com o arquivo já baixado. No fim cria `versoes/atual`, os ícones e o perfil da sandbox. Com `versoes/atual` no lugar, não faz nada: dali em diante quem atualiza é a página.

Numa versão instalada, `scripts/instalar` só tem os passos `python`, `atalho` e `sandbox`. O perfil do AppArmor chama-se `workspace-agent-instalado` e vale para `versoes/*/`: a senha é pedida uma vez, não a cada atualização, e o perfil de uma cópia de desenvolvimento no mesmo computador continua valendo.

Medido com o pacote de verdade, sem o download: 24 s.
