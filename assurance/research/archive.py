"""Verify the original evidence and recompute scores without a running service."""

import json
import re
from datetime import datetime
from pathlib import Path

from .collect import encode, now, write
from .design import ARMS, MODELS, checksum, design, prompt
from .score import evaluate, summarize, unique
from .suite import suite

PUBLISHED_SEAL = "05ba43c213c02baa6a8128e237870623436d88d6d1246421080c029c3c8eb4f7"

ROOT = Path(__file__).resolve().parents[2] / "evaluation" / "research"


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def register(folder):
    folder.mkdir(parents=True, exist_ok=False)
    write(folder / "registration.json", {"registered": now(), **design()})


def registration(folder):
    path = folder / "registration.json"
    record = read(path)
    if path.read_bytes() != encode({"registered": record["registered"], **design()}):
        raise ValueError("Registration or executable protocol changed")
    return record


def replay_case(case, arm, record):
    if record["id"] != case["id"] or record["arm"] != arm:
        raise ValueError("Wrong case or arm order")
    turns = record["turns"]

    def respond(opened):
        if len(opened) >= len(turns):
            raise ValueError("Missing investigation response")
        turn = turns[len(opened)]
        if turn["prompt"] != checksum(prompt(case, arm, opened).encode()):
            raise ValueError("Prompt changed")
        return turn

    result = evaluate(case, arm, respond)
    if len(result.pop("turns")) != len(turns):
        raise ValueError("Extra response after stop")
    return result


def local_report(folder, study, start, closed):
    runs = []
    previous = datetime.fromisoformat(start["started"])
    for i, model in enumerate(MODELS, 1):
        raw = read(folder / f"local-{i}.json")
        fingerprint = start["models"][model]
        if raw["model"] != model or not re.fullmatch("[a-f0-9]{64}", fingerprint):
            raise ValueError("Wrong model identity")
        cases = study["sealed"]
        plan = [(case, arm) for arm in ARMS for case in cases]
        rows = []
        elapsed = calls = 0
        for item, (case, arm) in zip(raw["results"], plan, strict=True):
            rows.append(replay_case(case, arm, item))
            for turn in item["turns"]:
                received = datetime.fromisoformat(turn["received"])
                if (
                    not previous
                    <= datetime.fromisoformat(turn["started"])
                    <= received
                    <= closed
                ):
                    raise ValueError("Invalid collection window")
                previous = received
                if (
                    any(
                        type(turn[k]) is not int or turn[k] < 0
                        for k in ("elapsed", "load", "input", "output")
                    )
                    or not turn["elapsed"]
                ):
                    raise ValueError("Invalid timings or token counts")
                calls += 1
                elapsed += turn["elapsed"]
        runs.append(
            {
                "model": model,
                "digest": fingerprint,
                "calls": calls,
                "elapsed": elapsed,
                "metrics": summarize(cases, rows),
                "rows": rows,
            }
        )
    return runs


def audit(folder):
    study = registration(folder)
    start = read(folder / "start.json")
    seal = read(folder / "seal.json")
    signature = checksum((folder / "seal.json").read_bytes())
    if folder.resolve() == ROOT.resolve() and signature != PUBLISHED_SEAL:
        raise ValueError("Published evidence seal changed")
    expected = ["registration.json", "start.json", "local-1.json", "local-2.json"]
    hashes = {name: checksum((folder / name).read_bytes()) for name in expected}
    if seal["hashes"] != hashes or start["registration"] != hashes["registration.json"]:
        raise ValueError("Recorded evidence changed")
    if not start["runtime"] or datetime.fromisoformat(
        study["registered"]
    ) > datetime.fromisoformat(start["started"]):
        raise ValueError("Invalid study start")
    runs = local_report(folder, study, start, datetime.fromisoformat(seal["closed"]))
    matrix = suite()
    return {
        "id": study["id"],
        "registration": start["registration"],
        "seal": signature,
        "runtime": start["runtime"],
        "local": runs,
        "suite": matrix,
        "suiteHash": checksum(encode(matrix)),
    }


def verify(folder=ROOT):
    expected = audit(folder)
    if (folder / "report.json").read_bytes() != encode(expected):
        raise ValueError("Report differs from offline replay")
    return expected
