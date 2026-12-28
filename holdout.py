"""Executable synthetic changes. Never read the oracle outcomes until predictions are on disk."""

import argparse
import hashlib
import json
import random
from pathlib import Path
from time import perf_counter

from analyst import generate_analysis
from intelligence import evaluate
from local_model import Ollama

ROOT = Path(__file__).resolve().parent
IDS = {
    "timeout": "SET-104",
    "normal": "SET-101",
    "funds": "SET-102",
    "replay": "SET-103",
}
DEFAULT = {
    "timeout": "stable",
    "normal": "exact",
    "funds": "reject",
    "replay": "skip",
    "boundary": "inclusive",
}
VALUES = {
    "timeout": ["by_attempt", "stable_v2"],
    "normal": ["add_fee", "exact_v2"],
    "funds": ["permit", "reject_v2"],
    "replay": ["post_again", "skip_v2"],
    "boundary": ["strict", "inclusive_v2"],
}


def exercise(config, scenario, amount=2500):
    # Isolated miniature posting engine, driven only by controlled config values.
    balance = 100000
    posted = set()
    settled = False
    statuses = []
    for attempt in range(2 if scenario in ("timeout", "replay") else 1):
        if settled and config["replay"].startswith("skip"):
            statuses.append(200)
            continue
        if config["funds"].startswith("reject") and (
            amount > balance or (amount == balance and config["boundary"] == "strict")
        ):
            statuses.append(409)
            break
        key = (
            attempt
            if (settled and config["replay"] == "post_again")
            or (not settled and config["timeout"] == "by_attempt")
            else 0
        )
        if key not in posted:
            posted.add(key)
            balance -= amount + (1 if config["normal"] == "add_fee" else 0)
        settled = not (scenario == "timeout" and attempt == 0)
        statuses.append(200 if settled else 504)
    return statuses, balance, len(posted)


def check(config, scenario, amount=2500):
    if scenario == "funds":
        return exercise(config, scenario, 100001) == ([409], 100000, 0)
    sequences = {"normal": [200], "timeout": [504, 200], "replay": [200, 200]}
    return exercise(config, scenario, amount) == (
        sequences[scenario],
        100000 - amount,
        1,
    )


def changes(seed):
    rng = random.Random(seed)
    variants = []
    for feature, values in VALUES.items():
        for value in values:
            for visible in [list(IDS), ["normal", "replay"], ["normal", "funds"]]:
                variants.append(({**DEFAULT, feature: value}, visible, feature))
    rng.shuffle(variants)
    return variants


def run(out, seed, model):
    out.mkdir(exist_ok=True, parents=True)
    variants = changes(seed)
    records = []
    for i, (config, visible, feature) in enumerate(variants):
        items = json.loads((ROOT / "demo/requirements.json").read_text())[:4]
        for r in items:
            r[-1] = [next(name for name, key in IDS.items() if key == r[0])]
            r[2] = "Critical"
            r[4] = "posting.json"
        tests = [
            {"name": n, "status": "passed" if check(config, n) else "failure"}
            for n in visible
        ]
        data = {
            "revision": "sample",
            "file": "posting.json",
            "requirements": items,
            "complete": True,
            "tests": tests,
            "diff": [
                "--- posting.json",
                "+++ posting.json",
                "@@ -1 +1 @@",
                f"-{feature} = {DEFAULT[feature]}",
                f"+{feature} = {config[feature]}",
            ],
        }
        start = perf_counter()
        report = evaluate(data, "sample")
        row = {
            "id": i + 1,
            "change": data["diff"][-1],
            "tests": tests,
            "green": report["green"],
            "assessment": report["status"],
            "rule_ms": round((perf_counter() - start) * 1000, 4),
            "next": None,
            "ai": None,
        }
        if report["green"] and report["findings"]:
            row["next"] = next(
                k for k, v in IDS.items() if v == report["findings"][0]["subject"]
            )
            if model:
                begin = perf_counter()
                try:
                    result = generate_analysis(
                        {**data, **report, "project": "northstar", "archived": False},
                        model,
                    )
                    row["ai"] = result["choice"]["test"]
                    row["model_digest"] = result["model_digest"]
                except ValueError:
                    row["rejected"] = True
                row["ai_seconds"] = round(perf_counter() - begin, 3)
        records.append(row)
        print(i + 1, row["assessment"], row["ai"], flush=True)
    filenames = [
        "intelligence.py",
        "observations.py",
        "local_model.py",
        "analyst.py",
        "holdout.py",
    ]
    predictions = {
        "seed": seed,
        "model": model.name if model else None,
        "records": records,
        "frozen": {
            p: hashlib.sha256((ROOT / p).read_bytes()).hexdigest() for p in filenames
        },
    }
    path = out / "predictions.json"
    path.write_text(json.dumps(predictions, indent=2) + "\n")
    records = json.loads(path.read_text())["records"]
    # Independent oracle over all four behaviors plus an amount never tried by candidate CI.
    labels = {}
    for row, (config, _, _) in zip(records, variants, strict=True):
        errors = [s for s in IDS if not check(config, s)]
        if not check(config, "normal", 100000):
            errors.append("exact balance")
        labels[row["id"]] = errors
    (out / "oracle.json").write_text(json.dumps(labels, indent=2) + "\n")
    defects = [r for r in records if labels[r["id"]]]
    safe = [r for r in records if not labels[r["id"]]]
    trials = [r for r in records if r["next"]]
    metrics = {
        "n": len(records),
        "defective": len(defects),
        "safe": len(safe),
        "ci_detected": sum(not r["green"] for r in defects),
        "rules_flagged": sum(r["assessment"] != "Ready" for r in defects),
        "safe_flagged": sum(r["assessment"] != "Ready" for r in safe),
        "misses": [r["id"] for r in defects if r["assessment"] == "Ready"],
        "trials": len(trials),
        "accepted": sum(bool(r["ai"]) for r in trials),
        "first_test_detected": {
            strategy: sum(r[strategy] in labels[r["id"]] for r in trials)
            for strategy in ("next", "ai")
        },
        "ai_with_rules_fallback": sum(
            (r["ai"] or r["next"]) in labels[r["id"]] for r in trials
        ),
        "hours_of_human_review_measured": False,
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    print(metrics)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--output", type=Path, default=Path(".local/holdout"))
    cli.add_argument("--seed", type=int, default=73952)
    cli.add_argument("--model")
    args = cli.parse_args()
    run(args.output, args.seed, Ollama(args.model) if args.model else None)
