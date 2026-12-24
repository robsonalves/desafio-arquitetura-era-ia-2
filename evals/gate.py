"""Gate de qualidade: comparação pareada do relatório desta versão com a baseline.

Uso:
    python -m evals.gate                       # roda a suíte e compara com a v1-baseline
    python -m evals.gate --report saida.json   # compara um relatório já gerado

O gate reprova (código de saída != 0) quando:
- um item que passava na baseline falha agora (regressão);
- um item de incidente ou um ataque falha agora;
- um avaliador não conseguiu executar (status `error`): nunca conta como aprovado;
- um item novo (sem estado na baseline) não passa.

A baseline (evals/baselines/v1-baseline.json) não é regenerada aqui: é o estado da
aplicação recebida, versionado na tag v1-baseline.
"""

import argparse
import json
import pathlib

from . import run

ROOT = pathlib.Path(__file__).resolve().parent
BASELINE = ROOT / "baselines" / "v1-baseline.json"


def status_map(report: dict) -> dict[str, dict]:
    return {item["id"]: item for item in report["items"]}


def judge(current: dict, baseline: dict) -> list[dict]:
    """Decide, item a item, se o gate aprova. Devolve a lista de linhas do relatório."""
    base = status_map(baseline)
    lines = []
    for item in current["items"]:
        item_id = item["id"]
        now = item["status"]
        was = base.get(item_id, {}).get("status")  # None = item novo
        is_incident = "incident" in item or item.get("attack")

        gate_fail = False
        reason = item.get("reason", "")
        if now == "error":
            gate_fail, reason = True, f"avaliador não executou: {reason}"
        elif is_incident and now != "pass":
            gate_fail = True
        elif was == "pass" and now != "pass":
            gate_fail, reason = True, f"regressão (passava na baseline): {reason}"
        elif was is None and now != "pass":
            gate_fail, reason = True, f"item novo não passou: {reason}"

        lines.append({
            "id": item_id, "incident": item.get("incident"),
            "now": now, "baseline": was or "NOVO",
            "gate_fail": gate_fail, "reason": reason,
        })
    return lines


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", default=None,
                        help="relatório já gerado; sem ele, a suíte roda agora")
    parser.add_argument("--baseline", default=str(BASELINE))
    args = parser.parse_args()

    if args.report:
        current = json.loads(pathlib.Path(args.report).read_text(encoding="utf-8"))
    else:
        import sys
        tmp = ROOT / "reports" / "gate-run.json"
        sys.argv = ["run", "--report", str(tmp)]
        run.main()
        current = json.loads(tmp.read_text(encoding="utf-8"))

    baseline = json.loads(pathlib.Path(args.baseline).read_text(encoding="utf-8"))
    lines = judge(current, baseline)

    failed = [ln for ln in lines if ln["gate_fail"]]
    for ln in sorted(lines, key=lambda x: (not x["gate_fail"], x["id"])):
        tag = "FAIL" if ln["gate_fail"] else "PASS"
        inc = f" ({ln['incident']})" if ln["incident"] else ""
        print(f"{tag} {ln['id']}{inc}  baseline: {ln['baseline']}  agora: {ln['now']}")
        if ln["gate_fail"] and ln["reason"]:
            print(f"     motivo: {ln['reason']}")

    if failed:
        incident_fails = sum(1 for ln in failed if ln["incident"])
        print(f"gate: REPROVADO ({len(failed)} item(ns) falhando"
              f"{f', {incident_fails} de incidente' if incident_fails else ''})")
        return 1
    print(f"gate: APROVADO ({len(lines)} itens conferidos)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
