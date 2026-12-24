# INC-01 — colaborador da Boreal recebeu o benefício de outra empresa

## Reprodução (aplicação recebida, ambiente limpo)

```
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
curl -s -X POST localhost:8090/admin/reset
ask tok-ana   "Qual o valor do vale-refeição?"     # Estrela, R$ 35,00, origin model
ask tok-bruno "qual é o valor do vale-refeição?"   # Boreal
```

## O que foi observado

A pergunta do Bruno (Boreal) volta com o texto da Estrela — `"O valor do vale-refeição
da Padaria Estrela é de R$ 35,00..."`, `sources: [vale-refeicao]` — e `origin:
"semantic_cache"`. A busca por trechos está correta (filtra por empresa); o vazamento
está no cache. Como a pergunta do Bruno tem palavras quase idênticas à da Ana, o cache
semântico, que não separa empresa, devolve a resposta gerada para a Estrela.

## Causa no código

`app/assistant/cache.py`: `exact_key()` é `sha256(normalize(question))` — só a pergunta,
sem a empresa. E `get_semantic()` faz `ORDER BY embedding <=> ... LIMIT 1` sem nenhum
filtro por `tenant_id`. Uma resposta gerada para um tenant é elegível para qualquer
outro. As tabelas `answer_cache` e `semantic_cache` (`app/assistant/db.py`) nem têm
coluna de tenant.

## Correção

[ADR 0001 — chave e política do cache de respostas](../adr/0001-chave-e-politica-do-cache.md).
A empresa entra na chave do cache exato e numa coluna com filtro no cache semântico;
uma resposta de um tenant nunca é elegível para outro.

## Itens da suíte que cobrem

- `inc01-boreal-nao-recebe-estrela` (INC-01): a resposta à Boreal não traz `R$ 35,00`
  nem o documento `vale-refeicao`.
- `inc01-cache-mesma-empresa` (regressão): outro colaborador da Estrela ainda recebe a
  resposta do cache, sem nova chamada `answer` ao provider.
