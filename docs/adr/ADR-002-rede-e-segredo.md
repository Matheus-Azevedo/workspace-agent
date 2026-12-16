# ADR-002 — Rede e segredo

**Estado:** aceite  
**Data:** 2026-12-01  
**Atualizado:** 2026-12-16

## Contexto

A bridge do SDK escuta em `127.0.0.1`. O app está noutra máquina, o celular. A chave `CURSOR_API_KEY` autentica o SDK na plataforma. O app precisa de outra credencial.

## Decisão

1. A bridge permanece em `127.0.0.1`. O app não recebe o endereço nem o token dela.
2. Este processo escuta a rede da casa e fala com a bridge por dentro. Fora de casa, o caminho é o túnel de saída do [ADR-003](ADR-003-tunel-de-saida.md).
3. O app autentica com um segredo gerado nesta máquina. A aba App da janela, na seção Cabo e Wi-Fi, mostra esse segredo e o endereço da rede da casa. Pedido sem o segredo é recusado, em casa e pelo túnel. Gerar outro invalida o anterior.
4. A pessoa grava a chave da plataforma na aba Conta da janela. O processo confirma na conta antes de guardar. Log, resposta e o app não a incluem.
5. Este canal não lê a conversa já aberta no editor e não implementa o pareamento do Remote Control.
6. Desde o [ADR-006](ADR-006-espacos.md), quem escuta a rede da casa, gera e confere o segredo é o guia, um processo sem janela, único na máquina. O segredo e o endereço da casa ficam na seção Celular do Início, não mais na aba App da janela. O runtime de cada espaço escuta só em `127.0.0.1` e aceita o guia por uma credencial interna. O segredo do celular não chega ao espaço. A chave da plataforma continua só no runtime do espaço e o guia não a lê.

## Consequências

- Sem o guia no ar, o destino desta máquina fica indisponível. A nuvem do app segue sozinha. Com o guia no ar, o espaço fechado sobe sem janela quando o celular pede.
- Trocar de celular pede o segredo de novo.
- O segredo não entra no git.

## Referências

- [02 — requisitos](../02-requisitos.md) (RF-006, RF-008, RNF-001, RNF-002, RNF-003)
- [ADR-003](ADR-003-tunel-de-saida.md)
