# ADR-009 — Wi-Fi cifrado e contrato do celular na versão 1

**Estado:** aceito  
**Data:** 2026-12-30

## Contexto

No Wi-Fi, o segredo do celular, os prompts e as respostas passavam em HTTP sem cifra ([ADR-002](ADR-002-rede-e-segredo.md)). Quem estivesse na mesma rede podia lê-los e usar o segredo. Nenhuma autoridade assina o certificado de um endereço de rede local, então HTTPS sozinho não diz ao app se quem atende é este computador.

Um envio repetido também podia abrir duas runs: o app desistia em 20 segundos, e o guia pode levar 40 para abrir um espaço e responder.

## Decisão

1. A porta 8765 atende HTTP e HTTPS. O guia vê no primeiro byte qual dos dois chegou. O endereço não muda.
2. O guia cria um certificado autoassinado, em `casa-tls.pem`, com permissão 0600. A biblioteca `cryptography`, que já vinha com outra, passa a dependência direta.
3. Antes de mandar o segredo, o app pede `GET /v1/identidade?n=<valor aleatório>`. O guia responde o HMAC-SHA256, com o segredo como chave, de uma etiqueta fixa, do valor e da impressão do certificado. O app confere com o certificado que viu na conexão. Um computador no meio do caminho tem outro certificado e não consegue essa resposta. Não há QR code nem código a digitar, e quem já conectou não conecta de novo.
4. O segredo tem 144 bits aleatórios. A resposta da prova não permite adivinhá-lo.
5. Depois do primeiro pedido cifrado e com o segredo certo, o Wi-Fi sem cifra recebe `426`. Gerar outro segredo desfaz a trava. Cabo e túnel chegam por `127.0.0.1` e não passam por ela.
6. As rotas ganham o prefixo `/v1`. Nele, o erro é `{"error": {"code", "message"}}`. A rota sem prefixo continua, com o erro em texto, para o app anterior. As duas respondem `404` a rota desconhecida, `405` a método errado e `400` a corpo que não é um objeto JSON. Toda resposta traz `X-Workspace-Agent-Api: 1`.
7. `POST /runs` e `POST /runs/{agentId}` aceitam `sendId`. O mesmo id com o mesmo texto devolve a run que já abriu, ou espera a que está abrindo. O runtime guarda os 500 mais novos na memória. Uma recusa não fica guardada.

## Consequências

- O app anterior continua funcionando com este guia até o app novo conectar pelo Wi-Fi. O app novo exige este guia.
- Quem já capturou o segredo no Wi-Fi antes desta versão continua com ele. Gerar outro resolve.
- Se o runtime do espaço reiniciar entre o envio e a repetição, a proteção contra repetição se perde.
- O túnel continua com o TLS da Cloudflare, que vê o conteúdo ([ADR-003](ADR-003-tunel-de-saida.md)).
- Sem a biblioteca `cryptography`, o guia sobe sem cifra e avisa em Logs. O app novo então não usa o Wi-Fi.
