# 0002. Reindexar tratando a remoção e invalidar os caches derivados

- Status: aceita
- Data: 2026-12-23
- Nível: solução

## Contexto

No INC-03, o RH removeu o `auxilio-academia` e o documento sumiu da lista, mas o
assistente seguiu dizendo `R$ 80,00`. Duas causas: o `reindex` percorria só os documentos
que ainda existem, então os `chunks` de um documento removido ficavam órfãos e eram
recuperados pela busca; e nem o `delete`/`upsert` nem o `reindex` tocavam nos caches de
resposta, então o que foi derivado do documento antigo (respostas já gravadas) sobrevivia
à mudança. O índice e os caches são estado derivado da base — e estado derivado
desatualiza.

## Opções consideradas

1. Só apagar os chunks órfãos. Resolve metade: a pergunta nova para de achar o trecho, mas a pergunta já feita ainda vem do cache.
2. Apagar chunks órfãos e invalidar os caches da empresa quando a base dela muda.
3. Invalidar por documento (só as respostas que citaram aquele doc). Frágil: uma resposta pode depender de um documento sem o citar.

## Decisão

Opção 2. `reindex` passou a ser idempotente de verdade: calcula os documentos que
deixaram de existir e apaga os `chunks` deles, além de reindexar os novos e alterados. E,
sempre que a base de uma empresa muda (algo indexado ou removido), `cache.invalidate`
apaga os dois caches daquela empresa. A invalidação é por empresa, não por documento,
porque uma resposta pode derivar de um documento sem o citar.

## Consequências

Melhora: documento revogado some das respostas (nova ou repetida); versão nova de um
documento passa a valer na hora, inclusive para perguntas já feitas. Pior: a primeira
pergunta de cada tema depois de qualquer publicação/remoção volta a chamar o modelo (o
cache da empresa foi zerado). É o preço de não servir resposta velha, e publicações são
raras perto das perguntas.

## Evidência

Itens `inc03-revogado-pergunta-nova`, `inc03-revogado-pergunta-repetida` e
`inc03-versao-alterada` da suíte. Pela borda: `DELETE /admin/documents/auxilio-academia`
e, em seguida, perguntas (nova e repetida) sobre academia não trazem `R$ 80,00` nem citam
o documento; publicar `home-office` com novo valor faz a próxima pergunta vir com o valor
novo.
