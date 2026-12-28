"""Freeze a new test set, collect local first replies once, and score offline."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from http.client import HTTPConnection
from pathlib import Path
from random import Random

from assurance.challenge.design import execute
from assurance.challenge.rules import RULES, calculate
from scripts import calibration14
from scripts.calibration14 import (
    MODEL,
    ROOT,
    encode,
    interval,
    parse,
    prompts,
    request,
    require,
    strict,
)

DATA = ROOT / "evaluation/v14.3"
DIGEST = "2d2e4b8fc7c0479b70f8cba9fc8bdb49a3c9a43a8a6da3873b724c9fca4672ef"
SEED = 1440120
THRESHOLD = 90
PORT = 11544


def checksum(data):
    return hashlib.sha256(data).hexdigest()


def save(path, data):
    with path.open("x", encoding="utf8") as stream:
        stream.write(encode(data))


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=strict)


def draw(family, rng):
    # Inputs outside the ranges used for prior fault-bearing cases.
    if family == "Parking":
        return {"minutes": rng.randint(16, 173), "rate": rng.randint(101, 149)}
    if family == "Utilities":
        return {"units": rng.randint(201, 380)}
    if family == "Promotion":
        return {"prices": rng.sample(range(50, 751), 7)}
    due = rng.choice([1, 2, 3, 4, 5, 8, 9, 10, 11, 12])
    end = due + rng.randint(4, 17)
    return {
        "due": due,
        "returned": end,
        "closed": rng.randint(due + 1, end - 1),
        "rate": rng.randint(101, 195),
    }


def prepare():
    rng = Random(SEED)
    cards, key = [], {}
    codes = iter(rng.sample(range(10000, 100000), 120))
    for family, rule in RULES.items():
        seen = set()
        arms = ["clean"] * 15 + ["shared", "program", "test"] * 5
        rng.shuffle(arms)
        for arm in arms:
            while True:
                inputs = draw(family, rng)
                clean = execute(family, inputs, faulty=False)
                fault = execute(family, inputs, faulty=True)
                marker = (
                    tuple(sorted(inputs["prices"]))
                    if "prices" in inputs
                    else tuple(inputs.values())
                )
                if marker not in seen and clean != fault:
                    seen.add(marker)
                    break
            truth, steps = calculate(family, inputs)
            require(clean == truth, "Implementations disagree")
            app = fault if arm in {"shared", "program"} else clean
            test = fault if arm in {"shared", "test"} else clean
            card = {
                "id": f"R{next(codes)}",
                "family": family,
                "rule": rule,
                "inputs": inputs,
                "program": app,
                "test": test,
            }
            card["prompt"] = prompts(card)[0]
            cards.append(card)
            key[card["id"]] = {
                "arm": arm,
                "expected": truth,
                "steps": steps,
                "answer": "PASS" if app == test == truth else "HOLD",
            }
    rng.shuffle(cards)
    return cards, {c["id"]: key[c["id"]] for c in cards}


def protocol():
    cards, key = prepare()
    files = {"prompts.json": cards, "answers.json": key}
    files["manifest.json"] = {
        "version": 1,
        "seed": SEED,
        "cases": len(cards),
        "scope": "One direct prompt per synthetic receipt. Keep every first reply. No follow-up.",
        "baseline": "Pass when program equals test, otherwise hold.",
        "control": "Compute the charge independently from inputs. Pass if program and test both match it.",
        "invalid": "No credit. Count separately from valid decisions. Exclude from probability summaries.",
        "highConfidenceMinimum": THRESHOLD,
        "modelDigest": DIGEST,
        "request": request("{prompt}"),
        "sha256": {
            name: checksum(encode(value).encode()) for name, value in files.items()
        },
    }
    return files


def freeze(base):
    base.mkdir(parents=True, exist_ok=False)
    for name, value in protocol().items():
        save(base / name, value)
    print(checksum((base / "manifest.json").read_bytes()), flush=True)


def local(path, payload=None):
    conn = HTTPConnection("127.0.0.1", PORT, timeout=180)
    try:
        conn.request(
            "GET" if payload is None else "POST",
            path,
            body=None if payload is None else json.dumps(payload),
            headers={"Content-Type": "application/json"},
        )
        response = conn.getresponse()
        require(response.status == 200, f"Local HTTP {response.status}")
        return json.loads(response.read(2_000_000), object_pairs_hook=strict)
    finally:
        conn.close()


def identity():
    tags = local("/api/tags")["models"]
    require(
        [m["digest"] for m in tags if m["name"] == MODEL] == [DIGEST],
        "Expected local model is unavailable",
    )
    return local("/api/version")["version"]


def line_for(record):
    """Reproduce the exact UTF-8 line written when each local response arrived."""
    return json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n"


def recording(base):
    public = base / "first-replies.json"
    rows = read(public)
    require(
        type(rows) is list and public.read_bytes() == encode(rows).encode(),
        "Published first replies changed",
    )
    original = "".join(line_for(row) for row in rows).encode()
    private = base / "first-replies.jsonl"
    if private.exists():
        require(
            private.read_bytes() == original,
            "Published first replies differ from capture",
        )
    return rows, original


def capture(base, seal):
    # Do not load the answers during collection. Use a separate directory if desired.
    require(
        checksum((base / "manifest.json").read_bytes()) == seal,
        "Manifest does not match frozen digest",
    )
    manifest = read(base / "manifest.json")
    require(
        checksum((base / "prompts.json").read_bytes())
        == manifest["sha256"]["prompts.json"],
        "Prompt drift",
    )
    cards = read(base / "prompts.json")
    version = identity()
    require(
        manifest["modelDigest"] == DIGEST
        and manifest["request"] == request("{prompt}"),
        "Request drift",
    )
    require(not (base / "first-replies.json").exists(), "A recording already exists")
    records = []
    with (base / "first-replies.jsonl").open("x", encoding="utf8") as output:
        started = datetime.now(UTC).isoformat()
        for i, card in enumerate(cards, 1):
            reply = local("/api/generate", request(card["prompt"]))
            record = {
                "id": card["id"],
                "promptSha256": checksum(card["prompt"].encode()),
                "raw": reply["response"],
                "completed": reply.get("created_at"),
                "model": reply["model"],
                "done": reply["done"],
                "reason": reply.get("done_reason"),
            }
            output.write(line_for(record))
            records.append(record)
            output.flush()
            require(
                record["done"] is True and record["model"] == MODEL,
                "Incomplete reply or wrong model",
            )
            print(f"{i}/{len(cards)} {card['id']}", flush=True)
    require(identity() == version, "Runtime changed")
    save(base / "first-replies.json", records)
    _, original = recording(base)
    save(
        base / "run.json",
        {
            "runtime": version,
            "started": started,
            "finished": datetime.now(UTC).isoformat(),
            "manifestSha256": seal,
            "repliesSha256": checksum(original),
        },
    )


def stamp(value):
    require(isinstance(value, str), "Missing observation timestamp")
    date = datetime.fromisoformat(value)
    require(date.tzinfo is not None, "Timestamp needs timezone")
    return date


def score(card, truth, parsed, raw):
    program, test = card["program"], card["test"]
    control = execute(card["family"], card["inputs"], faulty=False)
    return {
        "id": card["id"],
        **truth,
        "qwen": parsed["action"] if parsed else "INVALID",
        "confidence": parsed["confidence"] if parsed else None,
        "raw": raw,
        "agreement": "PASS" if program == test else "HOLD",
        "control": "PASS" if program == test == control else "HOLD",
    }


def observations(cards, key, replies, started, finished):
    previous = stamp(started)
    for card, reply in zip(cards, replies, strict=True):
        ident, text = card["id"], card["prompt"]
        require(
            type(reply) is dict
            and set(reply)
            == {"id", "promptSha256", "raw", "completed", "model", "done", "reason"}
            and reply["id"] == ident
            and reply["promptSha256"] == checksum(text.encode())
            and reply["model"] == MODEL
            and reply["done"] is True
            and reply["reason"] in {"stop", "length"}
            and type(reply["raw"]) is str,
            "Reply is not the first completed answer bound to this question",
        )
        moment = stamp(reply["completed"])
        require(previous < moment <= stamp(finished), "Replies are out of sequence")
        previous = moment
        # A truncated JSON object does not count even if the surviving prefix parses.
        parsed = parse(reply["raw"]) if reply["reason"] == "stop" else None
        yield score(card, key[ident], parsed, reply["raw"])


def matrix(rows, method):
    def count(answer, decision):
        return sum(r["answer"] == answer and r[method] == decision for r in rows)

    safe, unsafe = count("PASS", "PASS"), count("HOLD", "PASS")
    missed, blocked = count("PASS", "HOLD"), count("HOLD", "HOLD")
    holds = sum(r["answer"] == "HOLD" for r in rows)
    passes = len(rows) - holds
    return {
        "correctPass": safe,
        "falsePass": unsafe,
        "falseHold": missed,
        "correctHold": blocked,
        "invalid": sum(r[method] == "INVALID" for r in rows),
        "correct": safe + blocked,
        "falsePassRate": round(100 * unsafe / holds, 1) if holds else None,
        "falseHoldRate": round(100 * missed / passes, 1) if passes else None,
        "interval": interval(safe + blocked, len(rows)),
    }


def summarize(rows):
    valid = [r for r in rows if r["confidence"] is not None]
    n = len(valid)
    high = [r for r in valid if r["confidence"] >= THRESHOLD]
    wrong = [r["id"] for r in high if r["qwen"] != r["answer"]]
    return {
        "size": len(rows),
        "mustHold": sum(r["answer"] == "HOLD" for r in rows),
        "mustPass": sum(r["answer"] == "PASS" for r in rows),
        "methods": {m: matrix(rows, m) for m in ("qwen", "agreement", "control")},
        "highConfidence": {"minimum": THRESHOLD, "count": len(high), "errors": wrong},
        "meanConfidence": round(sum(r["confidence"] for r in valid) / n, 1)
        if n
        else None,
        "brier": round(
            sum(
                (r["confidence"] / 100 - (r["qwen"] == r["answer"])) ** 2 for r in valid
            )
            / n,
            4,
        )
        if n
        else None,
    }


def historical():
    """Earlier direct responses only. Keep the repeated prompts out of the denominator."""
    run = read(calibration14.DATA / "local-replies.json")
    earlier = calibration14.analyze(run)
    raw = {r["id"]: r["raw"] for r in run["records"] if r["form"] == "direct"}
    rows = []
    for card in earlier["rows"]:
        parsed = card["replies"]["direct"]
        truth = {field: card[field] for field in ("expected", "answer", "steps")}
        rows.append(score(card, truth, parsed, raw[card["id"]]))
    return {"summary": summarize(rows), "rows": rows}


def analyze(base):
    files = protocol()
    for name, value in files.items():
        require(
            (base / name).read_bytes() == encode(value).encode(),
            "Frozen file changed: " + name,
        )
    run = read(base / "run.json")
    replies, blob = recording(base)
    seal = checksum((base / "manifest.json").read_bytes())
    require(
        set(run)
        == {"runtime", "started", "finished", "manifestSha256", "repliesSha256"}
        and type(run["runtime"]) is str
        and bool(run["runtime"])
        and run["manifestSha256"] == seal
        and run["repliesSha256"] == checksum(blob),
        "Run does not match manifest and recorded responses",
    )
    rows = list(
        observations(
            files["prompts.json"],
            files["answers.json"],
            replies,
            run["started"],
            run["finished"],
        )
    )
    return {
        "summary": summarize(rows),
        "run": run,
        "rows": rows,
        "historical": historical(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=DATA)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--prepare",
        action="store_true",
        help="Create a new study directory and print its manifest digest",
    )
    group.add_argument(
        "--capture",
        metavar="SEAL",
        help="Collect first replies on 127.0.0.1:11544 using this manifest digest",
    )
    group.add_argument(
        "--score",
        action="store_true",
        help="Score a completed recording into a new report",
    )
    opts = parser.parse_args()
    if opts.prepare:
        freeze(opts.directory)
    elif opts.capture:
        capture(opts.directory, opts.capture)
    else:
        report = analyze(opts.directory)
        path = opts.directory / "report.json"
        if opts.score:
            save(path, report)
        else:
            require(path.read_bytes() == encode(report).encode(), "Report drift")
        print(encode(report["summary"]))


if __name__ == "__main__":
    main()
