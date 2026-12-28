"""Score frozen fixtures after prediction. Model output cannot override the policy."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from analyst import generate_analysis
from intelligence import evaluate
from local_model import Ollama

ROOT = Path(__file__).resolve().parent
FIX = ROOT / "evaluation/v1"
NOW = datetime(2026, 12, 26, tzinfo=UTC)


def predict(cases, models):
    results = []
    for case in cases:
        data = case["snapshot"]
        start = perf_counter()
        report = evaluate(data, case["current"], now=NOW)
        row = {
            "id": case["id"],
            "status": report["status"],
            "rule_ms": round(1000 * (perf_counter() - start), 4),
            "top": next((f["subject"] for f in report["findings"]), None),
            "category": next((f["category"] for f in report["failures"]), None),
            "models": {},
        }
        if report["green"] and any(
            not r["covered"] and r["severity"] == "Critical" for r in report["rows"]
        ):
            for model in models:

                class Capture(Ollama):
                    def generate(self, prompt, schema, entry=row):
                        answer = super().generate(prompt, schema)
                        entry["models"][self.name] = answer.copy()
                        return answer

                try:
                    item = generate_analysis(
                        {**data, **report, "archived": False, "project": "northstar"},
                        Capture(model),
                    )
                    row["models"][model].update(
                        accepted=True, choice=item["choice"], summary=item["summary"]
                    )
                except (ValueError, RuntimeError) as exc:
                    row["models"].setdefault(model, {}).update(
                        accepted=False, reason=str(exc)[:150]
                    )
                print(case["id"], model, row["models"][model]["accepted"], flush=True)
        results.append(row)
    return results


def score(rows, labels):
    if len(rows) != len(labels) or {r["id"] for r in rows} != labels.keys():
        raise ValueError("Missing or duplicated prediction")

    def count(expected, actual):
        matches = [r for r in rows if labels[r["id"]]["verdict"] == expected]
        return [sum(r["status"] == actual for r in matches), len(matches)]

    classified = [r for r in rows if labels[r["id"]]["category"]]
    critical = [r for r in rows if labels[r["id"]]["priority"]]
    result = {
        "cases": len(rows),
        "risks_caught": count("Needs review", "Needs review"),
        "insufficient_correct": count("Insufficient evidence", "Insufficient evidence"),
        "safe_correct": count("Ready", "Ready"),
        "classification": [
            sum(r["category"] == labels[r["id"]]["category"] for r in classified),
            len(classified),
        ],
        "rules_first_priority": [
            sum(r["top"] == labels[r["id"]]["priority"] for r in critical),
            len(critical),
        ],
        "rule_ms_mean": round(sum(r["rule_ms"] for r in rows) / len(rows), 4),
        "models": {},
        "disagreements": [
            r["id"]
            for r in rows
            if r["status"] != labels[r["id"]]["verdict"]
            or r["category"] != labels[r["id"]]["category"]
        ],
    }
    for name in sorted({n for r in rows for n in r["models"]}):
        trials = [(r, r["models"][name]) for r in rows if name in r["models"]]
        accepted = [(r, t) for r, t in trials if t["accepted"]]
        reference = sum(
            t["choice"]["requirement"] == labels[r["id"]]["priority"]
            and t["choice"]["test"] == labels[r["id"]]["test"]
            for r, t in accepted
        )
        result["models"][name] = {
            "accepted_correct": reference,
            "accepted": len(accepted),
            "attempted": len(trials),
            "rejected": [r["id"] for r, t in trials if not t["accepted"]],
            "mean_seconds": round(
                sum(t.get("seconds", 0) for r, t in trials) / len(trials), 3
            ),
            "api_fees_usd": 0,
        }
    return result


def run(folder, models):
    folder.mkdir(exist_ok=True, parents=True)
    inputs = json.loads((FIX / "inputs.json").read_text())
    signatures = {
        f: hashlib.sha256((ROOT / f).read_bytes()).hexdigest()
        for f in [
            "intelligence.py",
            "observations.py",
            "analyst.py",
            "local_model.py",
            "benchmark.py",
            "evaluation/v1/inputs.json",
        ]
    }
    rows = predict(inputs, models)
    (folder / "predictions.json").write_text(
        json.dumps({"sha256": signatures, "predictions": rows}, indent=2) + "\n"
    )
    labels = json.loads((FIX / "labels.json").read_text())
    result = score(rows, labels)
    (folder / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=ROOT / ".local/evaluation")
    cli.add_argument("--models", nargs="*", default=[])
    args = cli.parse_args()
    run(args.output, args.models)
