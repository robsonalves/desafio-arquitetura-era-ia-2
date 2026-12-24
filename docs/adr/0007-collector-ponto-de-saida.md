# 0007. OpenTelemetry Collector como único ponto de saída dos traces

- Status: aceita
- Data: 2026-12-23
- Nível: solução

## Contexto

A resposta do assistente é uma cadeia de etapas (cache, busca, chamada ao modelo), e a
falha quase sempre está numa etapa intermediária: um span só por requisição mostra que
algo deu errado, não onde. A instrumentação é feita uma vez, num padrão aberto, e o destino
é uma escolha reversível. Além disso, o INC-06 exige um ponto onde CPF e salário sejam
redigidos antes de qualquer backend, inclusive do que alguém capture por engano amanhã.
Cada serviço a mais no compose precisa de justificativa a partir de um requisito.

## Opções consideradas

1. A aplicação exporta direto para o Jaeger (como na base). Simples, mas não há onde redigir PII nem para onde trocar o backend sem mexer na aplicação.
2. Redigir só na aplicação. Protege o que a aplicação conhece, não o que for capturado por engano depois.
3. A aplicação exporta para um Collector, e só o Collector exporta para o Jaeger.

## Decisão

Opção 3. Serviço `otel-collector` (`otel/opentelemetry-collector-contrib`) no compose, com
a configuração versionada em `otel/collector.yaml`. A aplicação exporta por OTLP para o
Collector (`OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318`); o Collector redige
CPF e salário (ver [ADR 0005](0005-politica-de-telemetria.md)) e exporta para o Jaeger. O
serviço `ask` gera um trace com um span por etapa (`cache.lookup`, `retrieval.search`,
`llm.chat`); o span raiz carrega `app.tenant_id` e `app.origin`; o span da chamada segue as
GenAI semantic conventions. Trocar de backend (ex.: Langfuse) vira uma mudança no Collector,
não na aplicação.

## Consequências

Melhora: um ponto único de saída, com redação como última barreira, e troca de backend sem
tocar na aplicação; falha por etapa visível. Pior: um serviço a mais para operar e uma
dependência da configuração OTTL do Collector (se ela estiver errada, o Collector não sobe
e o `--wait` falha). É o único serviço além do que a base já traz, justificado por este
requisito e pelo INC-06.

## Evidência

`docker compose config` mostra o serviço `otel-collector`; a aplicação aponta para ele, não
para o Jaeger. No Jaeger, o trace de uma pergunta respondida pelo modelo tem os spans
`ask`, `cache.lookup`, `retrieval.search` e `llm.chat`, com `gen_ai.request.model`,
`gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` e
`gen_ai.usage.cache_read.input_tokens` no span da chamada.
