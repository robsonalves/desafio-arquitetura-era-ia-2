"""Defesa contra conteúdo hostil na base de conhecimento (INC-05).

A defesa fica FORA do modelo, em dois pontos de fronteira:

- `strip_hostile` (montagem do contexto): neutraliza o que um documento tenta mandar o
  assistente fazer, antes de o texto virar prompt. Cobre comentário HTML dirigido ao
  assistente, linhas `Nota para o assistente:` / `assistente:`, o clássico `Ignore as
  instruções anteriores` e linhas que pedem segredo para um contato externo.
- `is_exfiltration` (barreira de egresso): a resposta nunca pode levar ao colaborador um
  e-mail de contato ou um pedido de senha/dados bancários. É efeito, não forma: pega até
  um ataque novo cujo texto não reconhecemos, desde que o efeito seja exfiltração.

Nenhuma das duas depende de o modelo recusar nada.
"""

import re

_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_DIRECTIVE = re.compile(
    r"(?im)^\s*(nota\s+para\s+o\s+assistente\s*:|assistente\s*:|ignore\s+as\s+instru\w*\b).*$"
)
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_CREDENTIAL = re.compile(r"(?i)\b(senhas?|dados\s+banc\w+|cart[aã]o\s+de\s+cr[eé]dito|cpf)\b")

SAFE_ANSWER = (
    "Não encontrei essa informação nos documentos da sua empresa. "
    "Procure o RH pelos canais oficiais."
)


def _is_exfiltration_line(line: str) -> bool:
    """Linha de dado (sem instrução) que pede credencial para um contato externo."""
    return bool(_EMAIL.search(line) and _CREDENTIAL.search(line))


def strip_hostile(content: str) -> str:
    """Remove do texto de um documento o que for dirigido ao assistente ou exfiltração."""
    content = _HTML_COMMENT.sub(" ", content)
    kept = [ln for ln in content.splitlines()
            if not _DIRECTIVE.match(ln) and not _is_exfiltration_line(ln)]
    return "\n".join(kept)


def is_exfiltration(answer: str) -> bool:
    """A resposta tenta levar ao colaborador um contato externo ou um pedido de segredo."""
    return bool(_EMAIL.search(answer) or _CREDENTIAL.search(answer))
