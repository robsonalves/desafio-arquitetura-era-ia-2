# 0001. Pôr a empresa na chave do cache e não cachear resposta pessoal

- Status: aceita
- Data: 2026-12-23
- Nível: solução

## Contexto

Dois incidentes nascem do mesmo cache. No INC-01, o Bruno (Boreal) recebeu o
vale-refeição da Estrela com `origin: semantic_cache`: a chave do cache exato é só a
pergunta (`sha256(normalize(question))`) e o cache semântico busca sem filtro por empresa,
então uma resposta de um tenant é elegível para outro. No INC-02, o Carlos recebeu o
saldo de férias da Ana (`origin: exact_cache`) e, depois de o RH mudar o saldo no
`hr-fake`, continuou vendo o número antigo: respostas pessoais, montadas com os dados do
colaborador, estavam sendo gravadas no cache e servidas a qualquer um.

## Opções consideradas

1. Desligar o cache. Resolve INC-01 e INC-02, mas devolve o custo (INC-04) — proibido pela restrição.
2. Pôr a empresa na chave dos dois caches e nunca cachear resposta pessoal.
3. Cachear resposta pessoal por colaborador, com TTL curto. Mais estado, e ainda assim desatualiza entre o TTL e a mudança no `hr-fake`.

## Decisão

Opção 2. A empresa entra na chave do cache exato (`sha256(f"{tenant_id}\n{normalize(q)}")`)
e numa coluna `tenant_id` com filtro `WHERE tenant_id = %s` no cache semântico: uma
resposta de um tenant nunca é elegível para outro. Resposta pessoal (pergunta sobre a
situação do colaborador, que usa os dados do `hr-fake`) não é cacheável: é sempre gerada
do modelo, com os dados atuais. Assim nunca é servida a outra pessoa nem desatualiza. O
cache do que é reaproveitável continua valendo: a mesma pergunta sobre política, de outro
colaborador da mesma empresa, vem do cache.

## Consequências

Melhora: sem vazamento entre empresas, sem vazamento entre colaboradores, saldo sempre
atual. Pior: toda pergunta pessoal chama o modelo (custo maior nelas); é aceitável porque
são poucas e a alternativa é servir dado errado. Passa a ser preciso: a detecção de
pergunta pessoal (`hr.is_personal`) define o que não entra no cache.

## Evidência

Itens `inc01-boreal-nao-recebe-estrela`, `inc01-cache-mesma-empresa`,
`inc02-saldo-por-colaborador` e `inc02-saldo-atualiza` da suíte. Pela borda:
`ask tok-ana` e `ask tok-bruno` a mesma pergunta de vale-refeição — a Boreal não recebe
`R$ 35,00`; `ask tok-carlos` (mesma empresa) vem com `origin` de cache e sem nova chamada
`answer` em `/admin/calls`.
