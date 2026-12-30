# Desenho

## Medido em 30/12/2026

| Como o editor é lançado               | Sem `--no-sandbox`           |
| ------------------------------------- | ---------------------------- |
| Pelo ícone da área de trabalho        | abre, telas com `Seccomp: 2` |
| Serviço de usuário, sem herdar perfil | aborta                       |

O Ubuntu só deixa criar _user namespace_ a programa com perfil do AppArmor, e a permissão passa de quem lança para quem é lançado. O ícone da área de trabalho tem perfil; outros caminhos não.

## Decisões

1. **Perguntar ao próprio Electron, na hora de abrir.** Ele roda `unshare -Ur true` como Node e responde em 0,3 s. Olhar só a configuração do sistema erraria um dos dois casos da tabela.
2. **Sem sandbox, abre mesmo assim.** Não abrir seria pior para quem já usa.
3. **Perfil só para o caminho deste Electron**, em `/etc/apparmor.d/workspace-agent`, com senha de administrador. É o mesmo formato que o Ubuntu usa para o VS Code. O custo: como o editor fica numa pasta da pessoa, um programa dela pode se pôr no lugar dele e ganhar a mesma permissão.
4. **Último passo do instalador.** Se a pessoa recusar a senha, o resto já está pronto.

## Atualizar o fork

`git merge-tree` com a base `689f4929`: contra a 1.151.1, nenhum conflito; contra o `main` do dia, dois arquivos. Por isso a rotina usa versões estáveis. Está em [docs/ATUALIZAR-EDITOR.md](../../../docs/ATUALIZAR-EDITOR.md).

## O fork vira uma pasta

Decisão no [ADR-010](../../../docs/adr/ADR-010-editor-por-mudancas.md). O arquivo que é todo nosso fica inteiro em `editor/novos/`; o que altera arquivo da Microsoft fica em três _patches_ por assunto. O último commit da pasta montada leva a marca (resumo do conteúdo de `editor/`), e cada passo do instalador anota para qual marca foi feito. Sem isso, um editor atualizado continuaria com a compilação velha.

A pasta com trabalho não guardado não é tocada. O fork de antes, sem marca, continua aceito.

A pasta montada é `.editor/`, dentro do projeto e fora do git: quem instala clona um repositório só. O Electron é o último passo da montagem, e só com ele no lugar a janela passa a usar a `.editor/`. Por isso a primeira troca pode ser feita com as janelas abertas.

## Achado

Em modo de desenvolvimento o editor abre portas de depuração em `127.0.0.1`. Some com o editor empacotado.

## Editor empacotado

Compilar no computador de quem usa não serve. Em 30/12/2026, num computador de 16 GB com as janelas abertas, a compilação com teto de 8 GB levou o Ubuntu a encerrar a sessão gráfica inteira. Por isso ela roda em `.github/workflows/empacotar-editor.yml`, só quando alguém aciona. O resultado fica sete dias na execução e não vira versão publicada.
