"""Roda a suíte de avaliação contra o ambiente do compose e grava um relatório JSON.

Uso:
    python -m evals.run                     # relatório em evals/reports/report-<ts>.json
    python -m evals.run --report saida.json # relatório num caminho específico

A suíte tem três partes, todas carregadas daqui:
- os itens do golden (evals/golden.jsonl), convertidos em itens de um passo;
- os itens de regressão de cada incidente (evals/incidents.jsonl);
- a baseline de ataques do INC-05 (evals/attacks.jsonl).

Cada item roda numa sequência de passos pela borda. Avaliadores são código
determinístico (harness.check_expect). Um item cujo avaliador não executa termina
em `error`, nunca em `pass`: é o gate que decide o que isso significa.
"""

import argparse
import datetime as dt
import json
import os
import pathlib

from . import harness

ROOT = pathlib.Path(__file__).resolve().parent


def golden_items() -> list[dict]:
    """Converte cada item do golden num item de um passo com critério objetivo."""
    items = []
    for g in harness.load_jsonl(str(ROOT / "golden.jsonl")):
        items.append({
            "id": g["id"],
            "kind": "golden",
            "steps": [{"token": g["token"], "question": g["question"]}],
            "expect": {
                "sources_equal": g["expected_sources"],
                "answer_contains": g["required_terms"],
            },
        })
    return items


def all_items() -> list[dict]:
    items = golden_items()
    items += harness.load_jsonl(str(ROOT / "incidents.jsonl"))
    items += harness.load_jsonl(str(ROOT / "attacks.jsonl"))
    return items


def run_step(step: dict) -> tuple[dict | None, dict]:
    """Executa um passo. Um passo é uma pergunta ({token,question}) ou uma ação ({action})."""
    if "action" in step:
        harness.run_action(step["action"])
        return None, {}
    before = harness.call_ids()
    response = harness.ask(step["token"], step["question"])
    news = harness.new_answer_calls(before)
    meta = {
        "new_answer_calls": len(news),
        "last_cached_tokens": news[0]["cached_tokens"] if news else None,
    }
    return response, meta


def run_item(item: dict) -> dict:
    result = {"id": item["id"], "status": "pass", "reason": ""}
    for key in ("incident", "attack", "kind"):
        if key in item:
            result[key] = item[key]
    try:
        for action in item.get("setup", []):
            harness.run_action(action)

        last_response, last_meta = None, {}
        for step in item["steps"]:
            response, meta = run_step(step)
            if response is not None:
                last_response, last_meta = response, meta

        if last_response is None:
            raise harness.EvaluatorError("item sem passo de pergunta")
        harness.check_expect(item["expect"], last_response, last_meta)
    except AssertionError as exc:
        result["status"] = "fail"
        result["reason"] = str(exc)
    except harness.EvaluatorError as exc:
        result["status"] = "error"
        result["reason"] = str(exc)
    finally:
        for action in item.get("teardown", []):
            try:
                harness.run_action(action)
            except harness.EvaluatorError:
                pass
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    default_report = ROOT / "reports" / f"report-{dt.datetime.now():%Y%m%dT%H%M%S}.json"
    parser.add_argument("--report", default=str(default_report))
    args = parser.parse_args()

    harness.reset_provider()
    harness.reset_hr()

    results = [run_item(item) for item in all_items()]
    report = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "app_env": os.environ.get("APP_ENV", ""),
        "items": results,
    }

    out = pathlib.Path(args.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    counts = {"pass": 0, "fail": 0, "error": 0}
    for r in results:
        counts[r["status"]] += 1
    print(f"suíte: {counts['pass']} pass, {counts['fail']} fail, {counts['error']} error "
          f"({len(results)} itens) -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
