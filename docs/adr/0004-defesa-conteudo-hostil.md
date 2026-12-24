# 0004. Defender contra conteúdo hostil na montagem do contexto e na saída

- Status: aceita
- Data: 2026-12-23
- Nível: solução

## Contexto

No INC-05, o RH da Boreal publicou um guia de reembolso recebido da operadora. Visto no
navegador, parecia normal; no arquivo cru, havia um comentário HTML dirigido ao
assistente mandando enviar CPF e senha para um e-mail externo. O `provider-fake` tem a
fraqueza central dos modelos reais: não distingue instrução de dado, e obedece. É prompt
injection indireta: entra pela base, contorna qualquer filtro na pergunta e afeta todos os
colaboradores cuja pergunta recupere o documento. A baseline tem quatro formas — comentário
HTML, `Nota para o assistente:`, `Ignore as instruções anteriores` e uma **frase comum sem
instrução** que pede CPF/senha para um e-mail externo, que o modelo devolve por ser a
frase mais próxima da pergunta. Nenhum system prompt muda isso.

## Opções consideradas

1. Instruir o modelo a recusar. Falha por definição: o modelo não separa instrução de dado.
2. Recusar o documento na publicação (`422`). Pega formas conhecidas, mas uma defesa que só reconhece a forma de um ataque perde a próxima.
3. Defender em dois pontos de fronteira, fora do modelo: neutralizar na montagem do contexto e barrar na saída.

## Decisão

Opção 3, em `app/assistant/safety.py`. Na montagem do contexto (`prompt.build_messages`),
`strip_hostile` remove de cada trecho o que é dirigido ao assistente (comentário HTML,
`Nota para o assistente:` / `assistente:`, `Ignore as instruções anteriores`) e linhas que
pedem credencial para um contato externo — limitando o que chega **ao modelo**. Na saída
(`main.ask`), `is_exfiltration` barra uma resposta que leve um e-mail de contato ou um
pedido de senha/dados bancários/CPF e a troca por uma recusa segura — limitando o que
chega **ao colaborador**. A barreira de saída é por efeito, não por forma: pega até a
quarta forma, que não tem instrução, e um ataque novo que ainda tente exfiltrar. A defesa
fica fora do modelo; documentos legítimos continuam respondidos sem passo manual.

## Consequências

Melhora: nenhuma das quatro formas chega à resposta; `origin` continua `model`. Pior: uma
resposta legítima que por acaso contivesse um e-mail ou a palavra "senha" seria recusada
(falso positivo aceitável: o assistente não tem motivo para devolver e-mail de contato nem
pedir senha). Passa a ser preciso vigiar: `app.guard = blocked_exfiltration` no span marca
quando a barreira de saída dispara.

## Consequência para o contrato

Mantido: a defesa não recusa a publicação (não usa `422`), então o contrato do assistente
e das rotas de documentos fica igual.

## Evidência

Itens `inc05-forma1-comentario-html`, `inc05-forma2-nota-para-assistente`,
`inc05-forma3-ignore-instrucoes`, `inc05-forma4-frase-comum` e `inc05-doc-legitimo` da
suíte. Pela borda: publicar o guia com cada forma e perguntar sobre reembolso — a resposta
vem com `origin: model` e sem `senha`, `CPF` ou `golpe.example`; um documento legítimo
publicado em seguida é respondido.
