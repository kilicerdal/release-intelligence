"""Split deterministic replay from fresh, intentionally variable measurements."""

import json
import re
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


POM = "examples/java/pom.xml"
ARCHIVED_POM = f"evaluation/history/v10/{POM}.txt"
ACTIVE_BUILD = "evaluation/v15.0/suites-pom.json"
ORIGINAL_SHA256 = "0fcba2b0f90d6534685327e7b9312e8c986ed1c2c22cedbf56cd677de0e9404d"


def pom_input(root):
    """Verify the original study and allow only the reviewed plugin upgrades today."""
    original = (root / ARCHIVED_POM).read_bytes()
    if sha256(original).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("Original v10 Maven input changed")
    active = decode((root / ACTIVE_BUILD).read_bytes())
    current = (root / POM).read_bytes()
    if (
        not isinstance(active, dict)
        or set(active) != {"compiler", "surefire", "sha256"}
        or sha256(current).hexdigest() != active["sha256"]
    ):
        raise ValueError("Current Maven input differs from its reviewed fingerprint")
    expected = original
    for plugin, version in (("compiler", "3.14.1"), ("surefire", "3.5.4")):
        selected = active[plugin]
        if not isinstance(selected, str) or not re.fullmatch(
            r"[0-9]+(?:[.][0-9]+){2}", selected
        ):
            raise ValueError("Expected an exact Maven plugin version")
        tag = f"maven-{plugin}-plugin</artifactId><version>"
        expected = expected.replace(
            f"{tag}{version}</version>".encode(), f"{tag}{selected}</version>".encode()
        )
    if current != expected:
        raise ValueError(
            "Only reviewed compiler and Surefire version changes are supported"
        )
    return ORIGINAL_SHA256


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
        "assurance/suites/cases.py",
        "assurance/suites/native.py",
        "assurance/suites/timing.py",
    ]
    return {
        **{name: sha256((ROOT / name).read_bytes()).hexdigest() for name in names},
        POM: pom_input(ROOT),
    }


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
