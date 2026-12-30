# risco-do-fork

## Por quê

O editor abria sempre com `--no-sandbox`, sem a proteção que separa as telas do resto do computador. E o fork está numa versão de desenvolvimento do VS Code, sem caminho escrito para receber correções de segurança.

## O que muda

- A sandbox fica ligada sempre que funciona neste computador.
- O instalador ganha o passo que a libera no Ubuntu.
- O fork passa na checagem de tipos.
- O fork deixa de ser um repositório: as mudanças ficam em `editor/`, aplicadas sobre o VS Code oficial 1.151.1.
- Rotina escrita para atualizar o fork, sempre para uma versão estável.

## Fora desta change

- Trocar o editor em uso pelo montado de `editor/`: recompila o que as janelas abertas usam, então espera a pessoa escolher a hora.
- Apagar o repositório do fork no GitHub: só com autorização, depois da troca.
- Usar o editor empacotado no lugar do montado em `.editor/`. Esta change só o compila, no GitHub, e mede. Até a troca o editor segue em modo de desenvolvimento.
