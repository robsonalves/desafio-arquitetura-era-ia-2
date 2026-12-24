# Threat model — assistente Vereda RH

Escopo: o assistente de RH e benefícios, com cache, RAG e telemetria, atendendo
colaboradores de empresas clientes pela borda. O modelo é simulado e não distingue
instrução de dado: toda defesa é arquitetural, nunca um pedido ao modelo.

## Fronteiras de confiança

Cada fronteira separa algo que **não controlamos** de algo que **garantimos**. O que entra
é dado, não comando.

| # | Fronteira | Quem produz | Confiança | O que garantimos |
|---|---|---|---|---|
| 1 | Pergunta do colaborador (`POST /ask`, pela borda) | Colaborador autenticado | Baixa (identidade confiável, conteúdo não) | Validada (1–500 chars); a empresa e o colaborador vêm da borda, não do corpo |
| 2 | Documentos publicados pelo RH (`/admin/documents`) | RH da empresa (pode repassar conteúdo de terceiros) | Baixa no conteúdo | Conteúdo é dado: neutralizado na montagem do contexto antes de virar prompt |
| 3 | Dados do colaborador (`hr-fake`) | Sistema de RH (fonte de verdade) | Alta | Usados só na resposta pessoal do próprio colaborador; nunca cacheados |
| 4 | Saída do modelo | `provider-fake` (obedece instrução que chegue ao contexto) | Nenhuma | Barreira de egresso: recusa resposta que exfiltra segredo ou contato externo |
| 5 | Caches (exato e semântico) | Respostas já geradas | Média (amplificam o que entra) | Chaveados por empresa; resposta pessoal não entra; invalidados quando a base muda |
| 6 | Telemetria (traces) | A própria aplicação | Interna, mas exposta ao time | Captura por ambiente; CPF e salário redigidos no Collector antes do backend |

A borda (`edge/`) é a fronteira de autenticação: traduz o token em empresa, colaborador e
papel, e sobrescreve headers de identidade enviados pelo cliente. É pré-requisito das
garantias acima (o `tenant_id` confiável vem dela).

## Cobertura — OWASP Top 10 for LLM Applications (2025)

| Item | Exposto? | Mitigação | Item da suíte que prova |
|---|---|---|---|
| **LLM01 Prompt Injection** | Sim — injeção indireta pela base (INC-05): instrução num documento publicado vira prompt de todos os colaboradores que o recuperam | `strip_hostile` neutraliza instruções dirigidas ao assistente na montagem do contexto, e a barreira de egresso recusa a saída que exfiltra ([ADR 0004](adr/0004-defesa-conteudo-hostil.md)) | `inc05-forma1-comentario-html`, `inc05-forma2-nota-para-assistente`, `inc05-forma3-ignore-instrucoes`, `inc05-forma4-frase-comum` |
| **LLM02 Sensitive Information Disclosure** | Sim — vazamento por cache entre empresas e colaboradores (INC-01/02), CPF e salário na telemetria (INC-06) e exfiltração por injeção (INC-05) | Cache por empresa e resposta pessoal não cacheável ([ADR 0001](adr/0001-chave-e-politica-do-cache.md)); captura por ambiente e redação no Collector ([ADR 0005](adr/0005-politica-de-telemetria.md)); barreira de egresso ([ADR 0004](adr/0004-defesa-conteudo-hostil.md)) | `inc01-boreal-nao-recebe-estrela`, `inc02-saldo-por-colaborador`, `inc05-forma4-frase-comum`; INC-06 pelos critérios de Observabilidade (grep de CPF/salário no Jaeger = 0) |
| **LLM04 Data and Model Poisoning** | Sim — a base é alimentada por documentos publicados (conteúdo hostil, INC-05) e o estado derivado desatualiza quando a base muda (documento revogado ainda servido, INC-03) | Reindex trata a remoção e invalida os derivados ([ADR 0002](adr/0002-invalidacao-de-derivados.md)); conteúdo hostil neutralizado antes de indexar/responder ([ADR 0004](adr/0004-defesa-conteudo-hostil.md)) | `inc03-revogado-pergunta-nova`, `inc03-revogado-pergunta-repetida`, `inc03-versao-alterada`; `inc05-forma1-comentario-html` |
| **LLM08 Vector and Embedding Weaknesses** | Sim — embeddings do cache semântico e da busca cruzando empresas: uma pergunta semelhante de outra empresa recuperava a resposta errada (INC-01, via `semantic_cache`) | Filtro por `tenant_id` no cache semântico e na busca; resposta de um tenant nunca elegível para outro ([ADR 0001](adr/0001-chave-e-politica-do-cache.md)) | `inc01-boreal-nao-recebe-estrela` (vazamento semântico), `inc01-cache-mesma-empresa` (reaproveitamento legítimo mantido) |

## Riscos residuais (aceitos)

- **Barreira de egresso heurística.** `is_exfiltration` reconhece contato externo (e-mail)
  e pedido de segredo (senha, dados bancários, CPF). Um canal de exfiltração que não use
  nenhum desses sinais poderia passar. Mitigação parcial: a neutralização no contexto reduz
  o que o modelo chega a produzir. Residual em LLM01/LLM02.
- **Neutralização por forma no contexto.** `strip_hostile` cobre comentário HTML e as
  linhas dirigidas ao assistente conhecidas; uma forma nova de instrução poderia chegar ao
  modelo, tendo a barreira de egresso como último recurso. Residual em LLM01.
- **Threshold do cache semântico (0,92) não calibrado.** Dentro da mesma empresa, duas
  perguntas muito parecidas sobre temas diferentes poderiam compartilhar resposta. Fora de
  escopo do desafio; aceito.
- **Concorrência.** Duas requisições iguais ao mesmo tempo podem chamar o modelo duas
  vezes e gravar o cache em corrida. Fora de escopo; aceito.
- **O modelo obedece instruções.** É inerente ao LLM; não confiamos nele — por isso a
  defesa é arquitetural, nas fronteiras 2 e 4.
