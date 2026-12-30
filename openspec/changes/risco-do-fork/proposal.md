# risco-do-fork

## Por quê

O editor abria sempre com `--no-sandbox`, sem a proteção que separa as telas do resto do computador. E o fork está numa versão de desenvolvimento do VS Code, sem caminho escrito para receber correções de segurança.

## O que muda

- A sandbox fica ligada sempre que funciona neste computador.
- O instalador ganha o passo que a libera no Ubuntu.
- O fork passa na checagem de tipos.
- Rotina escrita para atualizar o fork, sempre para uma versão estável.

## Fora desta change

- Aplicar a atualização para a 1.151.1: recompila o editor em uso, então espera a pessoa escolher a hora.
- Editor empacotado: a compilação pede até 8 GB de memória. Até lá o editor segue em modo de desenvolvimento.
