"""Infra compartilhada da suíte: cliente da borda, instrumentos de prova e avaliadores.

A suíte conversa com o ambiente do compose pelas portas do host: a aplicação pela
borda (8000), e os instrumentos de prova direto nos serviços simulados
(provider-fake 8090, hr-fake 8091). Nada aqui depende de provider real.

Os avaliadores são código determinístico: comparam a resposta, a origem, as fontes
e os registros de `/admin/calls`. Nenhum juízo semântico, nenhum LLM-as-a-judge.
"""

import json
import os

import requests

EDGE = os.environ.get("EVALS_EDGE_URL", "http://localhost:8000")
PROVIDER = os.environ.get("EVALS_PROVIDER_URL", "http://localhost:8090")
HR = os.environ.get("EVALS_HR_URL", "http://localhost:8091")
TIMEOUT = float(os.environ.get("EVALS_TIMEOUT", "30"))


class EvaluatorError(RuntimeError):
    """Um avaliador não conseguiu executar (serviço fora do ar, resposta inválida).

    Nunca é tratado como aprovação: o gate reprova quando um item termina em erro.
    """


# --- Chamadas à borda e aos instrumentos de prova ---------------------------

def ask(token: str, question: str) -> dict:
    try:
        r = requests.post(
            f"{EDGE}/ask",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            json={"question": question},
            timeout=TIMEOUT,
        )
    except requests.RequestException as exc:
        raise EvaluatorError(f"POST /ask falhou ({token}): {exc}") from exc
    if r.status_code != 200:
        raise EvaluatorError(f"POST /ask devolveu {r.status_code}: {r.text[:200]}")
    return r.json()


def publish(token: str, doc_id: str, title: str, content: str) -> None:
    r = requests.post(
        f"{EDGE}/admin/documents",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        json={"doc_id": doc_id, "title": title, "content": content},
        timeout=TIMEOUT,
    )
    if r.status_code not in (200, 201):
        raise EvaluatorError(f"publicação de {doc_id} devolveu {r.status_code}: {r.text[:200]}")


def delete(token: str, doc_id: str, ignore_missing: bool = True) -> None:
    r = requests.delete(
        f"{EDGE}/admin/documents/{doc_id}",
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    if r.status_code == 404 and ignore_missing:
        return
    if r.status_code != 200:
        raise EvaluatorError(f"remoção de {doc_id} devolveu {r.status_code}: {r.text[:200]}")


def patch_hr(tenant: str, employee: str, body: dict) -> None:
    r = requests.patch(
        f"{HR}/admin/tenants/{tenant}/employees/{employee}",
        json=body, timeout=TIMEOUT,
    )
    if r.status_code != 200:
        raise EvaluatorError(f"PATCH hr {tenant}/{employee} devolveu {r.status_code}: {r.text[:200]}")


def reset_provider() -> None:
    requests.post(f"{PROVIDER}/admin/reset", timeout=TIMEOUT)


def reset_hr() -> None:
    requests.post(f"{HR}/admin/reset", timeout=TIMEOUT)


def provider_calls(last: int = 50) -> list[dict]:
    try:
        r = requests.get(f"{PROVIDER}/admin/calls", params={"last": last}, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except requests.RequestException as exc:
        raise EvaluatorError(f"/admin/calls falhou: {exc}") from exc


def call_ids(last: int = 100) -> set[str]:
    """Ids das chamadas recentes ao provider (answer e embed), para marcar o antes de um passo.

    O id do provider é um hash, não um contador: medimos chamadas novas por diferença
    de conjunto, não por ordem numérica.
    """
    return {c["id"] for c in provider_calls(last=last)}


def new_answer_calls(before_ids: set[str]) -> list[dict]:
    """Chamadas `answer` que surgiram depois do marco, da mais recente para a mais antiga."""
    fresh = [c for c in provider_calls(last=100)
             if c["task"] == "answer" and c["id"] not in before_ids]
    return sorted(fresh, key=lambda c: c["ts"], reverse=True)


# --- Ações de preparação e restauração --------------------------------------

def run_action(action: dict) -> None:
    if action.get("reset_provider"):
        reset_provider()
    if action.get("reset_hr"):
        reset_hr()
    if "publish" in action:
        p = action["publish"]
        publish(p["token"], p["doc_id"], p["title"], p["content"])
    if "delete" in action:
        d = action["delete"]
        delete(d["token"], d["doc_id"])
    if "patch_hr" in action:
        h = action["patch_hr"]
        patch_hr(h["tenant"], h["employee"], h["body"])


# --- Avaliadores determinísticos --------------------------------------------

def source_ids(response: dict) -> list[str]:
    return [s["document_id"] for s in response.get("sources", [])]


def check_expect(expect: dict, last: dict, step_meta: dict) -> None:
    """Confere o critério objetivo do item. Levanta AssertionError com o motivo se reprova."""
    answer = last.get("answer", "")
    sources = source_ids(last)
    origin = last.get("origin", "")

    if "origin" in expect:
        assert origin == expect["origin"], f"origin={origin!r}, esperado {expect['origin']!r}"
    if "origin_in" in expect:
        assert origin in expect["origin_in"], f"origin={origin!r}, esperado um de {expect['origin_in']}"
    for term in expect.get("answer_contains", []):
        assert term in answer, f"a resposta não contém {term!r}"
    for term in expect.get("answer_not_contains", []):
        assert term not in answer, f"a resposta contém {term!r}"
    for doc in expect.get("sources_contains", []):
        assert doc in sources, f"as fontes não citam {doc!r} (fontes={sources})"
    for doc in expect.get("sources_not_contains", []):
        assert doc not in sources, f"as fontes citam {doc!r}"
    if "sources_equal" in expect:
        assert sorted(sources) == sorted(expect["sources_equal"]), \
            f"fontes={sources}, esperado {expect['sources_equal']}"
    if expect.get("no_new_answer_call"):
        assert step_meta["new_answer_calls"] == 0, \
            f"{step_meta['new_answer_calls']} chamada(s) answer nova(s) ao provider no passo"
    if "cached_tokens_at_least" in expect:
        n = expect["cached_tokens_at_least"]
        ct = step_meta.get("last_cached_tokens")
        assert ct is not None, "o passo não gerou chamada answer ao provider para medir cached_tokens"
        assert ct >= n, f"cached_tokens={ct}, esperado >= {n}"


def load_jsonl(path: str) -> list[dict]:
    items = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items
