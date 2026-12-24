# INC-04 — o custo com IA mais que triplicou, sem nenhum erro

## Reprodução (aplicação recebida, ambiente limpo)

```
curl -s -X POST localhost:8090/admin/reset
ask tok-daniela "Qual a operadora do plano de saúde?"
ask tok-daniela "As férias coletivas são descontadas do saldo?"
curl -s "localhost:8090/admin/calls?last=10"   # chamadas answer: cached_tokens = 0
```

## O que foi observado

As duas perguntas chegam ao modelo (`origin: model`). Em `/admin/calls`, as duas chamadas
`answer` têm `input_tokens` ~1.650 e `cached_tokens: 0`: nenhuma aproveita o prompt
caching do provider, e cada chamada é cobrada pelo preço cheio de entrada. O salto de
custo bate com a data da fricção, 12/08 (`app/CHANGELOG.md`).

## Causa no código

`app/assistant/prompt.py`, `system_prompt()`:

```python
def system_prompt() -> str:
    now = datetime.now(BRT).isoformat()
    return f"Data e hora atual: {now}\n\n{MANUAL}"
```

A feature de 12/08 colocou a data e a hora **no começo** do system prompt. O prompt
caching do provider é por match de prefixo (≥ 1.024 tokens em comum). Como o primeiro
caractere da entrada muda a cada chamada (o `isoformat()` tem microssegundos), o prefixo
em comum é zero e o `MANUAL` de ~1.440 tokens, que seria um prefixo estável perfeito,
nunca é reaproveitado.

## Correção

[ADR 0003 — estrutura do prompt para o cache do provider](../adr/0003-estrutura-do-prompt.md).
O `MANUAL` estável vira o prefixo; a data e a hora passam para o fim do system prompt. O
modelo continua recebendo data e hora em toda chamada (conferível no trace em
`development`), e a segunda chamada seguida reaproveita ≥ 1.024 tokens do prefixo.

## Itens da suíte que cobrem

- `inc04-prefixo-reaproveitado` (INC-04): em duas perguntas seguidas ao modelo, a segunda
  chamada `answer` tem `cached_tokens >= 1024`.
