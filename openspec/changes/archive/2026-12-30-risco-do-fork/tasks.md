<!-- github-issue: Matheus-Azevedo/workspace-agent#40 -->

## 1. Sandbox

- [x] 1.1 Medir com e sem perfil do AppArmor
- [x] 1.2 Ligar a sandbox sempre que funcionar
- [x] 1.3 Passo `sandbox` no instalador
- [x] 1.4 Instalar o perfil neste computador e abrir pelo menu (pede a senha da pessoa)

## 2. Fork

- [x] 2.1 Checagem de tipos sem erro
- [x] 2.2 Rotina de atualização, só para versões estáveis
- [x] 2.3 Mudanças em `editor/`, com `scripts/editor` para montar, refazer e gerar
- [x] 2.4 Instalador monta o editor da versão oficial e recompila quando as mudanças mudam
- [x] 2.5 Montar do zero, compilar e abrir numa pasta separada
- [x] 2.6 Editor em `.editor/`, dentro do projeto; o `../code-oss` vale até ela ficar pronta
- [x] 2.7 Montar a `.editor/` neste computador e reabrir as janelas
- [x] 2.8 Aposentar o repositório do fork: arquivado no GitHub, pasta local apagada e reserva fora do código

## 3. Editor empacotado

- [x] 3.1 Compilar no GitHub, por uma rotina acionada à mão, e medir memória, tamanho e tempo
- [x] 3.2 Baixar o resultado e abrir com perfil separado: telas, sandbox e portas
