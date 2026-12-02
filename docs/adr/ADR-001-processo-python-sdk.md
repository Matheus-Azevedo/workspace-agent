# ADR-001 — Processo Python e SDK local

**Estado:** aceite  
**Data:** 2026-12-01  
**Atualizado:** 2026-12-02

## Contexto

A run na pasta desta máquina precisa do runtime local do SDK oficial. O cliente é o app em `cloud-agent`, noutro repositório. Os dois andam juntos e não compartilham o mesmo git.

## Decisão

1. Este repositório é o `workspace-agent`: um processo Python com `cursor-sdk`.
2. Quem dirige a run é o app. Este processo abre uma janela para o que se configura aqui. A janela tem a aba Configurações, com chave, a lista de modelos da conta confirmada, celular, túnel, o atalho da área de trabalho e, por último, a lista de pastas, e a aba Logs, com cada ação, cada falha, o retorno e a resposta da run. Auto é o modelo padrão. Ao subir, a janela aparece sem barra de endereço e sem abas do navegador. O motor é o Chrome ou o Edge, em modo aplicativo, na origem `127.0.0.1`. Fechar a janela encerra o processo. A janela não tem uma tela de conversa. A chave, o segredo, a URL do túnel e o prompt não entram no log. O atalho abre esta cópia do projeto.
3. O agente nasce com runtime `local` e `cwd` numa pasta cadastrada.
4. A change `fundacao` deste repositório não espera a do app.

## Consequências

- O computador fica ligado enquanto o processo atende o app.
- Arquivo ainda não commitado entra na run porque o `cwd` é o disco daqui.
- Cloud runtime do SDK fica fora. A nuvem é o `cloud-agent`, pela Cloud Agents API.

## Referências

- [03 — arquitetura](../03-arquitetura-e-stack.md)
- [ADR-002](ADR-002-rede-e-segredo.md)
