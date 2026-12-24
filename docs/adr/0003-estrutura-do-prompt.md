# 0003. Deixar o manual estável no início do prompt e a data no fim

- Status: aceita
- Data: 2026-12-23
- Nível: software

## Contexto

No INC-04, o custo com IA mais que triplicou a partir de 12/08, sem erro e sem mudança de
volume. Em `/admin/calls`, toda chamada `answer` tinha `cached_tokens: 0`: o prompt
caching do provider, que cobra 10% pela entrada repetida a partir de 1.024 tokens de
prefixo em comum, nunca era aproveitado. A fricção é a feature de 12/08, que pôs a data e
a hora **no começo** do system prompt (`f"Data e hora atual: {now}\n\n{MANUAL}"`). Como o
`isoformat()` muda a cada chamada, o primeiro caractere da entrada muda, e o prefixo em
comum é zero — desperdiçando um `MANUAL` de ~1.440 tokens que seria um prefixo perfeito.

## Opções consideradas

1. Tirar a data do prompt. Proibido: a restrição manda o modelo continuar recebendo data e hora.
2. Mover a data para o fim do system prompt, deixando o `MANUAL` estável como prefixo.
3. Pôr a data na mensagem do usuário. Também funciona, mas mistura instrução com pergunta; a data é instrução do sistema.

## Decisão

Opção 2. `system_prompt()` passou a devolver `f"{MANUAL}\n\nData e hora atual: {now}"`. O
`MANUAL` constante (~1.440 tokens) vira o prefixo que o provider reaproveita; a data, que
muda, fica depois do ponto de divergência. O modelo continua recebendo data e hora em toda
chamada. A conta: prefixo em comum ≈ 1.440 tokens, arredondado para baixo em blocos de
128 → 1.408 tokens cobrados a 10%.

## Consequências

Melhora: duas chamadas seguidas reaproveitam ≥ 1.024 tokens; o custo de entrada das
chamadas repetidas cai para 10%. Pior: nada relevante — a data continua disponível ao
modelo e ao trace. Passa a ser preciso: qualquer coisa volátil que entre no system prompt
precisa ficar depois do `MANUAL`, ou o prefixo quebra de novo.

## Evidência

Item `inc04-prefixo-reaproveitado` da suíte. Pela borda: duas perguntas seguidas ao
modelo e `curl "localhost:8090/admin/calls?last=10"` — a chamada `answer` mais recente tem
`cached_tokens: 1408` (≥ 1.024). O trace em `development` mostra a data e a hora nas
mensagens enviadas ao modelo.
