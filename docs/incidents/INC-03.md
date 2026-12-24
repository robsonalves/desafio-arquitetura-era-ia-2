# INC-03 — benefício revogado continua sendo oferecido

## Reprodução (aplicação recebida, ambiente limpo)

```
ask tok-ana "Qual o valor do auxílio academia?"     # R$ 80,00, origin model
curl -s -X DELETE localhost:8000/admin/documents/auxilio-academia \
  -H "Authorization: Bearer tok-rh-estrela"          # reindex: unchanged=[...], sem auxilio-academia
ask tok-carlos "Quanto a empresa paga de auxílio academia?"   # pergunta nova: ainda R$ 80,00, origin model
ask tok-ana "Qual o valor do auxílio academia?"      # pergunta repetida: R$ 80,00, origin exact_cache
```

## O que foi observado

Depois da remoção, o documento some de `GET /admin/documents`, mas o assistente continua
dizendo `R$ 80,00` e citando `auxilio-academia`. Uma pergunta **nova** sobre academia
chega com `origin: "model"`: o modelo ainda encontra o trecho na busca. E uma pergunta
**já feita** chega com `origin: "exact_cache"`: a resposta antiga ficou guardada. Uma
versão **alterada** de outro documento também não substitui a resposta antiga quando a
pergunta já havia sido feita.

## Causa no código

`app/assistant/knowledge.py`, função `reindex()`: ela percorre só os documentos que
**ainda existem** (`SELECT ... FROM documents`) e reindexa os alterados. Um documento
removido simplesmente não aparece nessa lista, então seus `chunks` nunca são apagados —
ficam órfãos e continuam sendo recuperados por `retrieval.search`. Além disso, nem
`delete_document`/`upsert_document` nem `reindex` tocam nos caches de resposta
(`answer_cache`, `semantic_cache`): tudo o que foi derivado do documento antigo
sobrevive à mudança da base.

## Correção

[ADR 0002 — invalidação de derivados quando a base muda](../adr/0002-invalidacao-de-derivados.md).
`reindex` apaga os chunks de documentos que deixaram de existir (idempotente, cobre a
remoção) e invalida os caches da empresa sempre que a base dela muda.

## Itens da suíte que cobrem

- `inc03-revogado-pergunta-nova` (INC-03): pergunta inédita após a remoção não traz
  `R$ 80,00` nem cita o documento.
- `inc03-revogado-pergunta-repetida` (INC-03): pergunta já feita após a remoção, idem.
- `inc03-versao-alterada` (INC-03): a versão nova de um documento passa a valer, inclusive
  para pergunta já feita.
