"""Split deterministic replay from fresh, intentionally variable measurements."""

import json
from hashlib import sha256

from assurance.intake.evidence import decode

from . import RECORDS, ROOT, cases, quality, shards, timing


def read(name):
    return decode((RECORDS / f"{name}.json").read_text())


def summary(receipts, intervals):
    pair, rows = quality.summarize(receipts)
    observed = timing.summarize(intervals)
    return {
        "native": pair,
        "shards": shards.examples(),
        "quality": quality.assess(rows),
        "timing": {**observed, "choice": timing.choose([timing.FIXED_PATH], observed)},
    }


def inputs():
    names = [
        "assurance/lab/drafts.py",
        "assurance/lab/scenarios.py",
        "assurance/blind/drafts.py",
        "assurance/study.py",
        "assurance/research/suite.py",
        "assurance/lab/durable.py",
        "bank/api.py",
        "bank/repaired.py",
        "bank/settlement.py",
        "bank/previous.py",
        "examples/java/pom.xml",
        "assurance/suites/cases.py",
        "assurance/suites/native.py",
        "assurance/suites/timing.py",
    ]
    return {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in names}


def encode(data):
    return json.dumps(data, indent=2, allow_nan=False) + "\n"


def verify():
    record = read("observations")
    if record["templates"] != cases.template_digests() or record["inputs"] != inputs():
        raise ValueError("Native templates or benchmark inputs changed")
    plan, parts = shards.sample()
    if read("plan") != plan or read("reports") != parts:
        raise ValueError("Sharding example changed")
    _, rows = quality.summarize(record["runners"])
    if read("maintenance") != rows:
        raise ValueError("Mutation observations changed")
    result = summary(record["runners"], record["timing"])
    if encode(result) != (RECORDS / "report.json").read_text():
        raise ValueError("Suite results differ from the recorded controls")
    return result
