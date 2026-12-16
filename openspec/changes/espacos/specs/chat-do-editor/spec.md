## MODIFIED Requirements

### Requirement: Dono da conversa

Cada conversa SHALL nascer no espaço da janela, com a conta do espaço, o `cwd` na raiz principal e os `dirs` nos outros diretórios. Uma conversa SHALL NOT mudar de espaço, de conta nem de `cwd`. As abas e o histórico SHALL ser só os do espaço. Um chat novo SHALL nascer no espaço da janela. Sair ou apagar a conta, no Início, SHALL deixar as conversas no disco do espaço. A mesma conta que entra de novo SHALL achar essas conversas.

#### Scenario: Chat novo

- **WHEN** a pessoa abre um chat novo na janela de Neoron
- **THEN** esse chat é do espaço Neoron, com a conta de Neoron

#### Scenario: Dois espaços abertos

- **WHEN** Neoron e Inova estão abertos
- **THEN** o histórico de Neoron não mostra as conversas de Inova

#### Scenario: Conta apagada

- **WHEN** a pessoa apaga, no Início, a conta de um espaço
- **THEN** as conversas desse espaço continuam no disco
- **THEN** o espaço não abre run até receber uma conta

### Requirement: Histórico e permanência

O histórico SHALL listar as conversas do espaço, inclusive aba já fechada, e SHALL reabrir o fio. Cada mudança do fio SHALL gravar `espacos/<id>/conversations.json`, no máximo uma vez por segundo, no fim de cada run e ao fechar, com troca atômica do arquivo. Cada conversa SHALL trazer o id do agente, o espaço, o `cwd` e os `dirs` em que nasceu, a conta e o fio. Esse arquivo SHALL NOT trazer a chave, o segredo, a credencial interna nem o token. O arquivo aberto SHALL voltar pelo workbench e SHALL NOT ser copiado nesse JSON. As conversas criadas neste editor SHALL ser as que o celular lista, continua e para em Diretório local, pelo guia. O celular SHALL NOT abrir o arquivo. O chat já aberto no editor do Cursor SHALL NOT entrar nessa lista. Quando o runtime encerra e sobe de novo, a continuação SHALL usar o mesmo agente já salvo, no `cwd` em que nasceu, e SHALL NOT abrir um agente novo com o texto antigo colado.

#### Scenario: Aba fechada

- **WHEN** a pessoa escolhe no histórico uma conversa cuja aba foi fechada
- **THEN** a aba volta com o fio que já tinha

#### Scenario: Queda do processo

- **WHEN** a run escreveu um texto e o runtime cai sem fechar a janela
- **THEN** `conversations.json` do espaço já tem esse texto

#### Scenario: Processo sobe de novo

- **WHEN** a conversa foi salva, o runtime encerrou, subiu de novo e o celular manda outra mensagem nesse agente
- **THEN** o id do agente é o mesmo, lido de `conversations.json` do espaço
- **THEN** a run retoma no `cwd` em que a conversa nasceu

#### Scenario: Conversa sem segredo

- **WHEN** o fio é gravado
- **THEN** `conversations.json` tem o id do agente, o espaço, a conta e o fio
- **THEN** a chave e a credencial interna não estão nesse arquivo
