# Desenho

- **Conferência por fora:** o guia pede `/v1/pronto` ao próprio endereço público, com um valor que só ele conhece. A escuta da casa responde 204, sem corpo. Sem esse valor, a rota é um pedido como outro qualquer e exige o segredo. O segredo do celular não entra na conferência.
- **Nome por HTTPS:** a pergunta do nome vai ao resolvedor público da Cloudflare, que já conhece o endereço. Perguntar ao da rede cedo demais deixa um "não existe" guardado no roteador, e o celular em casa sofreria com isso. Só quando o público não responde vale o da rede.
- **Demora:** depois de 10 minutos sem resposta, o cartão avisa e libera o endereço assim mesmo. A rede do computador pode impedir a conferência sem impedir o celular.
- **Guia antigo:** sem `tunnelReady` no documento, a página mantém o comportamento anterior.
