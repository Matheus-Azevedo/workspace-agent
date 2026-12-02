## Context

A página Túnel liga o quick tunnel com o comando `cloudflared`. Sem o binário, ligar cai no aviso de endereço inválido. O ADR-003 dizia que o binário já estava na máquina e que o processo não o instalava. A pessoa pediu um botão que confere e, se faltar, pergunta antes de instalar.

O domínio não abre socket e não vê o endereço de fora. A conferência e a instalação ficam no caso de uso do túnel.

## Goals / Non-Goals

**Goals:**

- Botão **Verificar cloudflared** na página, nos estados desligado e caído.
- Se o binário existe, a página diz que está instalado.
- Se não existe, um diálogo pergunta. Confirmar baixa o binário oficial. Cancelar não baixa.
- O teste injeta a busca e o download.

**Non-Goals:**

- Conta, credencial e execução do binário na instalação.
- Ligar o túnel como efeito da instalação.
- Pacote Python novo.

## Decisions

1. A busca olha o `PATH` e, em seguida, `~/.local/bin/cloudflared` se o arquivo for executável. O domínio não recebe esse caminho.
2. A instalação só corre depois do diálogo. O destino é `~/.local/bin/cloudflared`, com permissão de execução. Arquitetura `x86_64` baixa `cloudflared-linux-amd64`. `aarch64` baixa `cloudflared-linux-arm64`. A URL é `https://github.com/cloudflare/cloudflared/releases/latest/download/` mais esse nome. Outra arquitetura não baixa e a página diz que não foi possível instalar.
3. A gravação usa arquivo temporário e troca. Falha de rede, status diferente de 200 ou corpo vazio não deixa binário no destino. O processo não executa o arquivo nesse passo.
4. `GET /tunel?acao=verificar` confere. Ausente abre o diálogo. `POST /tunel/instalar` baixa. `GET /tunel` cancela o diálogo. O botão **Instalar** fica ocupado no envio.
5. Ligar o túnel continua usando o comando já definido. O executável é o caminho encontrado, ou o nome `cloudflared` se a busca não achar. Sem o binário, ligar segue no estado de falha que já existe.

## Risks / Trade-offs

- [O endereço `latest` muda o binário] → A página só baixa depois da confirmação, por HTTPS, do repositório oficial. O teste não acessa a rede.
- [`~/.local/bin` fora do `PATH`] → Ligar usa o caminho absoluto encontrado nessa pasta.
- [A arquitetura não é amd64 nem arm64] → Nada é baixado e a página diz que não foi possível instalar.

## Migration Plan

Não há arquivo de usuário até a pessoa confirmar. Apagar `~/.local/bin/cloudflared` desfaz a instalação. O túnel em si não muda de protocolo.

## Open Questions

Nenhuma.
