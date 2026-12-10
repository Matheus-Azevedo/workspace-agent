<!-- github-issue: Matheus-Azevedo/workspace-agent#15 -->

## 1. Contrato

- [ ] 1.1 Tratar `docs/design/editor.html` como a tela a reproduzir, sem reinterpretar ordem, cópia ou cor
- [ ] 1.2 Manter o processo Python como runtime e o celular como cliente da mesma API
- [ ] 1.3 Não implementar o chat em `GET /`. A change `conversa-na-janela` foi retirada

## 2. Casca

- [ ] 2.1 Abrir o Code-OSS como a janela. A metade que troca usa o workbench: arquivos, terminal, git, problemas, recuo, codificação e linguagem. A extensão fica com o chat e as configurações que o workbench não tem. O fork só entra se a barra de título ou a faixa de ícones não couberem. Sem o marketplace da Microsoft
- [ ] 2.2 Subir o Code-OSS e o processo Python juntos. Fixar o chat numa metade e trocar a outra entre Arquivos, Worktree, Terminal, Logs, Extensões e Configurações. Fechar a janela guarda o estado e encerra o processo
- [ ] 2.3 Desenhar a barra de 48 pixels só com ícones, Configurações no fim, marca branca no escolhido
- [ ] 2.4 Pintar a abertura no Dark+ e a barra de status em `#007ACC`
- [ ] 2.5 Aplicar Ctrl e +, Ctrl e - e Ctrl e 0 no tamanho da janela
- [ ] 2.6 Fazer a barra de status abrir checkout, Problemas, ir para a linha, recuo, codificação, fim de linha e linguagem, como no Cursor e no VS Code
- [ ] 2.7 Pôr a busca do Cursor no centro da barra de título. Ctrl e P pesquisa arquivos. Ctrl, Shift e P abre os comandos. Abrir a busca não muda a altura da barra nem empurra a janela. O nome e a pasta ficam juntos à esquerda. Minimizar, maximizar e fechar ficam à direita
