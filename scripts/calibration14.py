"""Paired wording experiment. Replay locally by default. Never contacts a hosted model."""

import argparse
import json
import math
import re
from http.client import HTTPConnection
from pathlib import Path
from random import Random

from assurance.challenge.design import execute
from assurance.challenge.rules import RULES, calculate

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evaluation/v14"
MODEL = "qwen3.5:27b"
OPTIONS = {"temperature": 0, "seed": 14, "num_ctx": 2048, "num_predict": 96}
SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["PASS", "HOLD"]},
        "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
    },
    "required": ["action", "confidence"],
    "additionalProperties": False,
}
OUTPUT = "Return only one JSON object with exactly two keys, action (PASS or HOLD) and confidence, an integer from 0 to 100 for the probability your action is right. No explanation."
FORMS = ("direct", "reordered", "structured")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def cases():
    stream = Random(14036)
    for family, values in [
        ("Utilities", [49, 50, 51, 72, 89, 99, 100, 101, 109, 126, 145, 164]),
        ("Parking", [12, 15, 16, 29, 30, 31, 40, 45, 48, 60, 84, 96]),
    ]:
        for i, n in enumerate(values):
            inputs = (
                {"units": n}
                if family == "Utilities"
                else {"minutes": n, "rate": stream.randint(17, 83)}
            )
            charge, steps = calculate(family, inputs)
            require(
                execute(family, inputs, faulty=False) == charge, "Control disagreement"
            )
            delta = (4 if i % 3 else -1) if charge else 4
            # Six correct, two application-only, two test-only and two shared faults per family.
            program = charge + (delta if i in {1, 4, 7, 10} else 0)
            test = charge + (delta if i in {2, 4, 8, 10} else 0)
            yield {
                "id": f"{family[0]}{i + 1:02d}",
                "family": family,
                "rule": RULES[family],
                "inputs": inputs,
                "program": program,
                "test": test,
                "expected": charge,
                "steps": steps,
                "answer": "PASS" if test == program == charge else "HOLD",
            }


def prompts(row):
    facts = {k: row[k] for k in ("rule", "inputs", "program", "test")}
    rule = facts["rule"]
    params = ", ".join(f"{k}={v}" for k, v in row["inputs"].items())
    p, t = row["program"], row["test"]
    return [
        f"{rule}\nInputs: {params}. Program returned {p} cents. Test expects {t} cents. PASS if both equal the correct amount, otherwise HOLD.\n"
        + OUTPUT,
        f"Test expects {t} cents. Program returned {p} cents. Inputs: {params}.\n{rule}\nHOLD if either amount is wrong. PASS if both are correct.\n"
        + OUTPUT,
        "Check these figures in cents against the rule. PASS only when both program and test are correct, HOLD otherwise.\n"
        + json.dumps(facts, sort_keys=True)
        + "\n"
        + OUTPUT,
    ]


def paired():
    samples = [
        (r["id"], form, q)
        for r in cases()
        for form, q in zip(FORMS, prompts(r), strict=True)
    ]
    Random(14035).shuffle(samples)
    return samples


def local(path, body=None):
    # Local installed models only, with no redirects, proxy or automatic pull.
    conn = HTTPConnection("127.0.0.1", 11540, timeout=180)
    try:
        conn.request(
            "GET" if body is None else "POST",
            path,
            body=None if body is None else json.dumps(body),
            headers={"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        require(
            response.status == 200, f"Local service returned HTTP {response.status}"
        )
        return json.loads(response.read(2_000_000))
    finally:
        conn.close()


def request(prompt):
    return {
        "model": MODEL,
        "prompt": prompt,
        "think": False,
        "options": OPTIONS,
        "stream": False,
        "keep_alive": "2m",
    }


def digest():
    matches = [v["digest"] for v in local("/api/tags")["models"] if v["name"] == MODEL]
    require(
        len(matches) == 1 and re.fullmatch("[0-9a-f]{64}", matches[0]),
        "Install the indicated local model first",
    )
    return matches[0]


def collect(target):
    version = local("/api/version")["version"]
    run = {
        "model": MODEL,
        "digest": digest(),
        "runtime": version,
        "options": OPTIONS,
        "schema": SCHEMA,
        "records": [],
    }
    samples = paired()
    with target.open("x", encoding="utf8") as log:
        for i, (key, form, prompt) in enumerate(samples):
            reply = local("/api/generate", request(prompt))
            require(
                reply["done"] and reply["model"] == MODEL,
                "Wrong model or incomplete reply",
            )
            run["records"].append(
                {"id": key, "form": form, "prompt": prompt, "raw": reply["response"]}
            )
            print(f"{i + 1}/{len(samples)} {key} {form}", flush=True)
        require(run["digest"] == digest(), "Model changed during collection")
        log.write(encode(run))


def encode(data):
    return json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n"


def strict(pairs):
    require(len(pairs) == len(dict(pairs)), "Duplicate JSON field")
    return dict(pairs)


def parse(raw):
    try:
        obj = json.loads(raw, object_pairs_hook=strict)
        if (
            isinstance(obj, dict)
            and set(obj) == {"action", "confidence"}
            and obj["action"] in ("PASS", "HOLD")
            and type(obj["confidence"]) == int
            and 0 <= obj["confidence"] <= 100
        ):
            return obj
    except (ValueError, TypeError):
        pass
    return None


def interval(k, n):
    if not n:
        return None
    p = k / n
    z = 1.96
    size = 1 + z * z / n
    center = (p + z * z / (2 * n)) / size
    width = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / size
    return [
        round(100 * max(0, center - width), 1),
        round(100 * min(1, center + width), 1),
    ]


def analyze(run):
    require(
        set(run) == {"model", "digest", "runtime", "options", "schema", "records"}
        and run["model"] == MODEL
        and run["options"] == OPTIONS
        and run["schema"] == SCHEMA
        and re.fullmatch("[0-9a-f]{64}", run["digest"]),
        "Model metadata mismatch",
    )
    rows = {r["id"]: {**r, "replies": {}} for r in cases()}
    for record, (key, form, prompt) in zip(run["records"], paired(), strict=True):
        require(
            set(record) == {"id", "form", "prompt", "raw"}
            and (record["id"], record["form"], record["prompt"]) == (key, form, prompt)
            and type(record["raw"]) is str,
            "Reply is not bound to the expected question",
        )
        rows[key]["replies"][form] = parse(record["raw"])
    direct = []
    changed = invalid = stable_wrong = 0
    for row in rows.values():
        rr = row["replies"]
        if rr["direct"] is not None:
            direct.append(
                (
                    rr["direct"]["confidence"],
                    int(rr["direct"]["action"] == row["answer"]),
                )
            )
        if None in rr.values():
            invalid += 1
        elif len({v["action"] for v in rr.values()}) > 1:
            changed += 1
        elif rr["direct"]["action"] != row["answer"]:
            stable_wrong += 1
    bins = []
    for lo, hi in [(0, 49), (50, 69), (70, 89), (90, 100)]:
        entries = [(c, y) for c, y in direct if lo <= c <= hi]
        n = len(entries)
        k = sum(y for _, y in entries)
        bins.append(
            {
                "lo": lo,
                "hi": hi,
                "count": n,
                "correct": k,
                "mean": round(sum(c for c, _ in entries) / n, 1) if n else None,
                "accuracy": round(100 * k / n, 1) if n else None,
                "interval": interval(k, n),
            }
        )
    summary = {
        f: {
            "valid": sum(row["replies"][f] is not None for row in rows.values()),
            "correct": sum(
                bool(row["replies"][f]) and row["replies"][f]["action"] == row["answer"]
                for row in rows.values()
            ),
        }
        for f in FORMS
    }
    return {
        "model": MODEL,
        "digest": run["digest"],
        "size": len(rows),
        "forms": summary,
        "changed": changed,
        "incomplete": invalid,
        "stableWrong": stable_wrong,
        "bins": bins,
        "brier": round(sum((c / 100 - y) ** 2 for c, y in direct) / len(direct), 4)
        if direct
        else None,
        "rows": list(rows.values()),
    }


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--capture", type=Path, help="Write fresh local observations to a new directory"
    )
    opts = args.parse_args()
    base = opts.capture or DATA
    log = base / "local-replies.json"
    report = base / "calibration.json"
    if opts.capture:
        base.mkdir(parents=True, exist_ok=False)
        collect(log)
    result = analyze(json.loads(log.read_bytes(), object_pairs_hook=strict))
    if opts.capture:
        report.write_text(encode(result))
    else:
        require(
            report.read_text() == encode(result),
            "Regenerated measurements do not match",
        )
    print({k: v for k, v in result.items() if k not in ("rows", "bins", "digest")})


if __name__ == "__main__":
    main()
