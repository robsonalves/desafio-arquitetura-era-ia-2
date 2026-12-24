# 0006. Gate por comparação pareada com a baseline, local e no CI

- Status: aceita
- Data: 2026-12-23
- Nível: solução

## Contexto

Precisamos de um portão que impeça a volta dos seis incidentes e rode onde a decisão é
tomada, no PR. Uma média ("reprovar abaixo de 0,80") não diz o que piorou nem impede que
um item crítico quebre enquanto a média sobe, e um avaliador que não executa não pode
contar como aprovado — em sistema com IA, a falha é uma resposta plausível com `200`, que
o monitoramento tradicional não vê.

## Opções consideradas

1. Média da suíte com limiar. Esconde regressão item a item.
2. Comparação pareada de cada item com o mesmo item na baseline da aplicação recebida.
3. Rodar só os itens de incidente. Perde as regressões que uma correção pode reabrir.

## Decisão

Opção 2. A baseline é o relatório da aplicação recebida, versionado em
`evals/baselines/v1-baseline.json` na tag `v1-baseline` e nunca regenerada na `main`. O
gate (`python -m evals.gate`) roda a suíte inteira e compara item a item. Reprova (saída
≠ 0) quando: um item que passava na baseline falha agora; um item de incidente ou um
ataque falha agora; ou um avaliador não executa (status `error`) — avaliador quebrado nunca
é aprovado. Um item novo, sem estado na baseline, é exigido passar. A saída lista cada item
reprovado com o motivo e o estado dele na baseline. A suíte roda inteira a cada correção
porque uma correção pode resolver um incidente e reabrir outro.

## Consequências

Melhora: regressão e quebra de avaliador viram reprovação visível; o gate roda no PR via
GitHub Actions. Pior: a baseline precisa ser mantida honesta (um commit marcado com
`v1-baseline` cujo `app/` não seja o da base invalida tudo). Passa a ser preciso: subir o
ambiente limpo antes de cada rodada do gate.

## Evidência

`python -m evals.gate` na `main` aprova (24 itens). Trocando só o `app/` pelo da
`v1-baseline` (`git checkout --no-overlay v1-baseline -- app`), reprova listando os 11
itens de incidente. Com `docker compose stop app`, reprova por erro de avaliador. O
workflow `.github/workflows/gate.yml` roda o gate em push e pull request.
