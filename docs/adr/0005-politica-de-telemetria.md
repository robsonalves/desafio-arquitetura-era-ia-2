# 0005. Captura de conteúdo por ambiente e redação de PII no Collector

- Status: aceita
- Data: 2026-12-23
- Nível: solução

## Contexto

No INC-06, o DPO achou CPF e salário de colaboradores nos traces de produção do Jaeger. A
aplicação capturava a pergunta, o prompt (que inclui o bloco do colaborador, com CPF e
salário) e a resposta em atributos de span, de forma incondicional, e exportava direto
para o Jaeger. Todo o time de engenharia tem acesso ao Jaeger, e os traces ficam semanas.
São duas necessidades legítimas em tensão: o suporte precisa ver o que o assistente
recebeu; o DPO precisa que CPF e salário não fiquem espalhados.

## Opções consideradas

1. Nunca capturar conteúdo. Protege o DPO, cega o suporte.
2. Sempre capturar e confiar que ninguém abre. Não é controle.
3. Captura decidida pelo ambiente + redação de PII no Collector, última barreira antes do backend.

## Decisão

Opção 3. A captura de conteúdo é uma configuração só, `CAPTURE_CONTENT = APP_ENV ==
"development"`: em `production` nenhum conteúdo (pergunta, mensagens ao modelo, resposta)
vai para o trace; em `development` as mensagens enviadas ao modelo vão, para o suporte
investigar. Independente disso, a aplicação exporta para um OpenTelemetry Collector, e só
o Collector exporta para o Jaeger. No Collector (`otel/collector.yaml`), um processador
`transform` com OTTL redige, em qualquer ambiente, o padrão de CPF
(`\d{3}\.\d{3}\.\d{3}-\d{2}`) e os valores de salário (reais com separador de milhar) de
todos os atributos de span, antes de exportar. Redigir na aplicação e no Collector protege
coisas diferentes: a aplicação decide o que capturar; o Collector protege inclusive do que
alguém capturar por engano amanhã.

## Consequências

Melhora: produção sem conteúdo nos traces; development útil ao suporte; CPF e salário nunca
chegam ao Jaeger. Pior: um serviço a mais no compose (o Collector, justificado no
[ADR 0007](0007-collector-ponto-de-saida.md)) e uma dependência da regex de redação estar
correta. Passa a ser preciso: subir em `development` só quando necessário e documentar os
dois modos no README.

## Evidência

Verificado pela API de traces do Jaeger. Em produção,
`curl "localhost:16686/api/traces?service=vereda-assistant&limit=500"` não traz o texto da
pergunta nem PII. Em qualquer ambiente, o `grep` pelo CPF (`\d{3}\.\d{3}\.\d{3}-\d{2}`) e
pelos salários (`4.850,00|3.200,00|7.400,00|5.950,00`) dá `0`. Em `development`, o trace
mostra as mensagens ao modelo com a data e a hora, e CPF/salário aparecem como
`[CPF-REDIGIDO]` / `[SALARIO-REDIGIDO]`. O span da chamada traz as GenAI conventions
(`gen_ai.request.model`, `gen_ai.usage.*`).
