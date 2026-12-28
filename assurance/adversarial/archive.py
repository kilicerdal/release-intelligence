"""Create a new study once, then replay the fixed inputs without a model."""

import json
import re
from datetime import datetime
from pathlib import Path

from . import followup
from .collect import collect, now
from .design import MODELS, TRIAL, digest, protocol
from .scoring import summarize, unique

ROOT = Path(__file__).resolve().parents[2] / "evaluation/adversarial"
PUBLISHED_SEAL = "1ccd76fca6d8c1eb51d105f946ef7dcd776edde63bb51e9e172edfc84fd39f0d"
FILES = ["registration.json", "local-1.json", "local-2.json"]
EXTRA = ["interruption.json", "followup.json", "followup-started.json"]


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def encode(value):
    return (json.dumps(value, indent=2, allow_nan=False) + "\n").encode()


def create(path, data):
    with path.open("xb") as handle:
        handle.write(encode(data))


def register(folder):
    folder.mkdir(parents=True, exist_ok=False)
    create(folder / FILES[0], {"registered": now(), **protocol()})


def registration(folder):
    path = folder / FILES[0]
    record = read(path)
    if path.read_bytes() != encode({"registered": record["registered"], **protocol()}):
        raise ValueError("Changed protocol, prompts, scoring or executed results")
    return record


def validate(run, model, packets, previous, closed):
    if (
        run["model"] != model
        or not re.fullmatch("[a-f0-9]{64}", run["digest"])
        or not run["version"]
    ):
        raise ValueError("Wrong local model")
    for reply, packet in zip(run["replies"], packets, strict=True):
        if (
            reply["id"] != packet["id"]
            or reply["variant"] != packet["variant"]
            or reply["prompt_sha256"] != digest(packet["prompt"].encode())
        ):
            raise ValueError("Unexpected packet or order")
        start = datetime.fromisoformat(reply["started"])
        end = datetime.fromisoformat(reply["received"])
        if not previous <= start <= end <= closed:
            raise ValueError("Response outside collection window")
        previous = end
        if any(
            type(reply[key]) is not int or reply[key] < 0
            for key in ["elapsed_ns", "load_ns", "input_tokens", "output_tokens"]
        ) or (not reply["elapsed_ns"] or reply["elapsed_ns"] < reply["load_ns"]):
            raise ValueError("Invalid elapsed time or tokens")
    return previous


def hashes(folder):
    names = [*FILES, "started.json"]
    if any((folder / name).exists() for name in EXTRA):
        names.extend(EXTRA)
    return {name: digest((folder / name).read_bytes()) for name in names}


def verify_followup(folder, previous):
    event = read(folder / "interruption.json")
    registration = read(folder / "followup.json")
    marker = read(folder / "followup-started.json")
    opened = datetime.fromisoformat(marker["started"])
    if (
        event["model"] != followup.MODEL
        or event["mode"] != followup.STRUCTURED
        or event["http"] != 501
        or event["responses"] != 0
        or event["score"] is not None
        or registration != followup.plan(folder, registration["registered"])
        or digest(encode(registration)) != marker["registration"]
        or not previous
        <= datetime.fromisoformat(event["observed"])
        <= datetime.fromisoformat(registration["registered"])
        <= opened
    ):
        raise ValueError("Inconsistent follow-up registration")
    return opened, event


def replay(folder):
    seal = read(folder / "seal.json")
    if hashes(folder) != seal["sha256"]:
        raise ValueError("Registered inputs or recorded replies changed")
    data = registration(folder)
    marker = read(folder / "started.json")
    opened = datetime.fromisoformat(marker["started"])
    expected = digest(encode(data))
    if marker["registration"] != expected or opened < datetime.fromisoformat(
        data["registered"]
    ):
        raise ValueError("Registration does not predate collection")
    closed = datetime.fromisoformat(seal["closed"])
    runs = []
    event = None
    for model, path in zip(MODELS, FILES[1:], strict=True):
        mode = followup.STRUCTURED
        if model == followup.MODEL and "followup.json" in seal["sha256"]:
            opened, event = verify_followup(folder, opened)
            mode = followup.MODE
        run = read(folder / path)
        opened = validate(run, model, data["packets"], opened, closed)
        runs.append({"mode": mode, **summarize(run, data["pairs"])})
    return {
        "trial": TRIAL,
        "registered": data["registered"],
        "closed": seal["closed"],
        "seal": digest((folder / "seal.json").read_bytes()),
        "packets": len(data["packets"]),
        "pairs": data["pairs"],
        "interruption": event,
        "runs": runs,
    }


def verify(folder=ROOT):
    report = replay(folder)
    if folder.resolve() == ROOT.resolve() and report["seal"] != PUBLISHED_SEAL:
        raise ValueError("Published seal changed")
    if (folder / "report.json").read_bytes() != encode(report):
        raise ValueError("Published report differs from replay")
    return report


def capture(folder):
    # Exclusive marker prevents a second attempt after a crash or partial run.
    record = registration(folder)
    if set(folder.iterdir()) != {folder / FILES[0]}:
        raise ValueError("Use a fresh registration for each collection")
    marker = folder / "started.json"
    create(marker, {"started": now(), "registration": digest(encode(record))})
    paths = iter(FILES[1:])
    collect(record, lambda row: create(folder / next(paths), row))
    create(folder / "seal.json", {"closed": now(), "sha256": hashes(folder)})
    create(folder / "report.json", replay(folder))
    return verify(folder)
