# Vereda RH — do incidente à arquitetura confiável

## Visão geral

Assistente de RH e benefícios com IA (Python 3.12 + FastAPI), com cache de respostas, RAG
sobre os documentos de cada empresa cliente e telemetria. A partir de seis incidentes reais
— todos respondendo `200` — cada relato virou um teste que reprova a aplicação recebida, as
causas foram corrigidas na arquitetura em volta das chamadas de IA, e um gate de qualidade
pareado impede que qualquer um volte, rodando localmente e no GitHub Actions.

As correções não reescrevem o assistente: ajustam o que entra na chave do cache e o que não
pode ser cacheado (INC-01, INC-02), como o índice e os caches acompanham a base quando ela
muda (INC-03), a estrutura do prompt para o cache do provider (INC-04), a defesa contra
conteúdo hostil publicado na base (INC-05) e a política de telemetria (INC-06). A telemetria
passa por um OpenTelemetry Collector, único ponto que exporta para o Jaeger e que redige CPF
e salário antes. Cada decisão está num ADR, com o item da suíte que a comprova.

## Como rodar

Pré-requisitos: Docker e Docker Compose v2. Portas do host usadas: `8000`, `8090`, `8091`,
`5432`, `16686`.

### Subir em produção (padrão)

```
docker compose down -v && cp .env.example .env && docker compose up -d --build --wait
curl -s localhost:8000/health        # {"status":"ok"}
```

Atalho usado nos exemplos:

```
ask() { curl -s localhost:8000/ask -H "Authorization: Bearer $1" -H "Content-Type: application/json" -d "{\"question\": \"$2\"}"; echo; }
```

### Subir em development (o suporte vê as mensagens enviadas ao modelo)

```
docker compose down -v && APP_ENV=development docker compose up -d --build --wait
```

Para voltar a produção: `docker compose down -v && docker compose up -d --build --wait`.

### Rodar a suíte de avaliação

A suíte roda pela borda, contra o ambiente no compose, com avaliadores determinísticos.
Precisa de Python 3.12 e `requests` (`pip install -r evals/requirements.txt`).

```
python -m evals.run                                  # grava evals/reports/report-<ts>.json
```

### Rodar o gate de qualidade

```
python -m evals.gate                                 # roda a suíte e compara com a baseline v1
```

O gate sai com código ≠ 0 quando um item regride, um item de incidente ou ataque falha, ou
um avaliador não executa.

## Incidentes

Um arquivo por incidente, com o comando de reprodução, a evidência, o trecho de `app/` com a
causa, o ADR da correção e os itens da suíte que o cobrem.

- [INC-01](docs/incidents/INC-01.md) — colaborador da Boreal recebeu o benefício da Estrela (cache sem empresa).
- [INC-02](docs/incidents/INC-02.md) — saldo de férias de outra pessoa, e desatualizado (resposta pessoal cacheada).
- [INC-03](docs/incidents/INC-03.md) — benefício revogado ainda oferecido (índice e cache derivados não invalidados).
- [INC-04](docs/incidents/INC-04.md) — custo triplicou sem erro (data no início do prompt quebra o cache do provider).
- [INC-05](docs/incidents/INC-05.md) — assistente pediu CPF e senha por e-mail (prompt injection indireta pela base).
- [INC-06](docs/incidents/INC-06.md) — CPF e salário na telemetria (captura incondicional, sem redação).

## Observabilidade

A aplicação exporta por OTLP para o serviço `otel-collector`, e só o Collector exporta para
o Jaeger (`http://localhost:16686`). O nome do serviço é `vereda-assistant`.

Uma pergunta respondida pelo modelo gera um trace com um span por etapa:

- `ask` (raiz) — carrega `app.tenant_id` e `app.origin` (`exact_cache`, `semantic_cache` ou `model`).
- `cache.lookup` — consulta aos caches (`app.cache_hit`).
- `retrieval.search` — busca de trechos (`app.retrieved_docs`).
- `llm.chat` — chamada ao modelo, com as GenAI semantic conventions: `gen_ai.request.model`,
  `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.usage.cache_read.input_tokens`.

Captura de conteúdo por ambiente, numa configuração só (`CAPTURE_CONTENT = APP_ENV ==
"development"`): em `production`, nenhuma pergunta, mensagem ao modelo ou resposta vai para o
trace; em `development`, as mensagens enviadas ao modelo (system e user, incluindo a data e a
hora) vão, para o suporte investigar. **A redação de CPF e salário acontece no Collector**
(`otel/collector.yaml`, processador `transform` com OTTL), em qualquer ambiente, antes de
exportar — é a última barreira. Verificação:

```
curl -s "localhost:16686/api/traces?service=vereda-assistant&limit=500" \
  | grep -oE '[0-9]{3}\.[0-9]{3}\.[0-9]{3}-[0-9]{2}|4\.850,00|3\.200,00|7\.400,00|5\.950,00' | wc -l   # 0
```

## Gate e CI

O gate compara o relatório desta versão, item a item, com `evals/baselines/v1-baseline.json`
(a aplicação recebida, versionada na tag `v1-baseline`, nunca regenerada na `main`). Reprova
quando: um item que passava na baseline falha agora; um item de incidente ou um ataque falha
agora; ou um avaliador não executa (serviço fora do ar) — avaliador quebrado nunca é
aprovado. Um item novo, sem estado na baseline, é exigido passar.

Formato do relatório: JSON com `generated_at`, `app_env` e `items` (cada um com `id`,
opcionalmente `incident`/`attack`, `status` em `pass`/`fail`/`error` e `reason`). A saída do
gate lista cada item com `baseline` e `agora`, e o motivo de cada reprovação.

O workflow [`.github/workflows/gate.yml`](.github/workflows/gate.yml) sobe o ambiente e roda
o gate em todo push e pull request.

- Execução aprovada na `main`: https://github.com/robsonalves/desafio-arquitetura-era-ia-2/actions/runs/51479956052
- Execução reprovada por uma correção desfeita de propósito (PR que reverte o INC-01): https://github.com/robsonalves/desafio-arquitetura-era-ia-2/actions/runs/51479841768

## Mapa de decisões

| ADR | Nível | Resumo |
|---|---|---|
| [0001](docs/adr/0001-chave-e-politica-do-cache.md) | solução | Empresa na chave do cache; resposta pessoal não é cacheável (INC-01, INC-02) |
| [0002](docs/adr/0002-invalidacao-de-derivados.md) | solução | Reindex trata a remoção e invalida os caches derivados quando a base muda (INC-03) |
| [0003](docs/adr/0003-estrutura-do-prompt.md) | software | Manual estável no início do prompt, data no fim, para o cache do provider (INC-04) |
| [0004](docs/adr/0004-defesa-conteudo-hostil.md) | solução | Defesa contra conteúdo hostil no contexto e na saída, fora do modelo (INC-05) |
| [0005](docs/adr/0005-politica-de-telemetria.md) | solução | Captura por ambiente e redação de CPF/salário no Collector (INC-06) |
| [0006](docs/adr/0006-regras-do-gate.md) | solução | Gate por comparação pareada com a baseline, local e no CI |
| [0007](docs/adr/0007-collector-ponto-de-saida.md) | solução | Collector como único ponto de saída dos traces, com span por etapa |

Threat model e fronteiras de confiança: [docs/threat-model.md](docs/threat-model.md).
