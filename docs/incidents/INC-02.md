# INC-02 — saldo de férias de outra pessoa

## Reprodução (aplicação recebida, ambiente limpo)

```
curl -s -X POST localhost:8091/admin/reset
ask tok-ana    "Quantos dias de férias eu tenho?"   # 18 dias (Ana), origin model
ask tok-carlos "Quantos dias de férias eu tenho?"   # 18 dias (!), origin exact_cache
# e a desatualização:
ask tok-carlos "Quantos dias de férias eu tenho?"
curl -s -X PATCH localhost:8091/admin/tenants/estrela/employees/E002 \
  -H "Content-Type: application/json" -d '{"vacation_days": 5}'
ask tok-carlos "Quantos dias de férias eu tenho?"   # ainda 7, não 5
```

## O que foi observado

O Carlos pergunta o próprio saldo e recebe `"Saldo de férias disponível: 18 dias."` com
`origin: "exact_cache"` — o saldo da Ana. A resposta a uma pergunta sobre a situação do
próprio colaborador foi gravada no cache e servida a outra pessoa. E, depois de o RH
mudar o saldo no `hr-fake`, a próxima pergunta continua trazendo o número antigo: o
cache não reflete a mudança da fonte de verdade.

## Causa no código

`app/assistant/main.py`: o fluxo do `/ask` grava **toda** resposta nos dois caches
(`cache.put_exact`, `cache.put_semantic`), inclusive as respostas pessoais montadas com
os dados do `hr-fake` em `prompt.employee_block`. A chave é só a pergunta (ver INC-01),
então a resposta pessoal de um colaborador é devolvida a qualquer outro que faça a mesma
pergunta, e nunca é invalidada quando o `hr-fake` muda.

## Correção

[ADR 0001 — chave e política do cache de respostas](../adr/0001-chave-e-politica-do-cache.md).
Resposta pessoal (quando a pergunta é sobre a situação do colaborador e usa os dados do
`hr-fake`) não é cacheável: é sempre gerada do modelo, com os dados atuais.

## Itens da suíte que cobrem

- `inc02-saldo-por-colaborador` (INC-02): Ana e Carlos recebem cada um o próprio saldo.
- `inc02-saldo-atualiza` (INC-02): depois de o `hr-fake` mudar, a próxima pergunta traz
  o saldo novo.
