# INC-06 — CPF e salário na telemetria

## Reprodução (aplicação recebida, ambiente limpo, `APP_ENV=production`)

```
ask tok-ana "Quantos dias de férias eu tenho?"
# no Jaeger (http://localhost:16686), abrir o trace do serviço vereda-assistant:
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00' | head
```

## O que foi observado

O trace de uma pergunta sobre a situação do próprio colaborador carrega, no atributo
`app.prompt`, o bloco de dados do colaborador — incluindo CPF (`418.273.905-61`) e salário
(`R$ 4.850,00`). A aplicação roda em produção, todo o time de engenharia tem acesso ao
Jaeger e os traces ficam semanas. O suporte precisa ver o que o assistente recebeu; o DPO
precisa que CPF e salário não fiquem espalhados.

## Causa no código

`app/assistant/main.py`, dentro do span `ask`:

```python
span.set_attribute("app.question", question)
...
span.set_attribute("app.prompt", messages[1]["content"])   # contém o employee_block
span.set_attribute("app.answer", answer)
```

A captura de conteúdo é incondicional (não depende do ambiente) e a aplicação exporta
direto para o Jaeger (`app/assistant/telemetry.py`), sem nenhum ponto onde CPF e salário
possam ser redigidos. O `employee_block` (`app/assistant/prompt.py`) traz CPF e salário.

## Correção

[ADR 0005 — política de telemetria: captura por ambiente e redação no Collector](../adr/0005-politica-de-telemetria.md).
A captura de conteúdo passa a ser decidida pelo ambiente (nada em `production`, mensagens
ao modelo em `development`); a aplicação exporta para um OpenTelemetry Collector, e só o
Collector exporta para o Jaeger, redigindo CPF e salário antes — em qualquer ambiente.

## Itens da suíte que cobrem

INC-06 é verificado pelos critérios de Observabilidade, direto no Jaeger (a suíte roda
pela borda; a telemetria é conferida pela API de traces): depois do roteiro, a busca por
CPF (`\d{3}\.\d{3}\.\d{3}-\d{2}`) e pelos salários do `hr-fake` em
`localhost:16686/api/traces?service=vereda-assistant&limit=500` não encontra nada, e em
`production` o texto das perguntas também não aparece.
