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
- **App do celular:** passa a dizer a versão dele ao conectar. Até lá a página mostra «Não informada».
- **Primeira versão:** `0.1.0`, na hora de divulgar. Antes disso, o teste usa versões de mentira neste computador.

## A ficha da versão

Cada versão publicada traz `versao.json`:

| Campo      | O que é                                    |
| ---------- | ------------------------------------------ |
| `programa` | a versão, igual à da etiqueta (`v0.2.0`)   |
| `editor`   | a versão do VS Code                        |
| `arquivo`  | o nome do arquivo a baixar, na mesma lista |
| `sha256`   | o resumo desse arquivo                     |

A mesma ficha fica na raiz de uma cópia instalada. Sem ela, ou com `.git`, a cópia é de desenvolvimento e não tem botão de atualizar.
