# Alterações durante a construção

## 2026-12-01

O pytest da change falhou em `test_account_maps_status`. O confirmador de produção chama o abridor com `timeout` nomeado. Parte dos abridores falsos do teste não aceitava esse argumento. O teste passou a aceitar. A conta, a página e a spec não mudaram.
