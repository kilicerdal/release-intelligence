"""Audit the pinned model, registration, one-shot responses and scorecard offline."""

import re
from pathlib import Path

from assurance.blind.archive import stamp
from assurance.research.archive import read
from assurance.research.collect import encode
from assurance.research.design import checksum

from . import protocol, score

PUBLISHED_SEAL = "0d91ff94dadadef89b1c7481f5d33f293f80178466b4817cd62341df341f07c8"


def expected(path, data):
    if path.read_bytes() != encode(data):
        raise ValueError(f"Different evidence in {path.name}")


def inspect_trial(folder):
    folder = Path(folder)
    registration = read(folder / "registration.json")
    expected(
        folder / "registration.json",
        {"time": registration["time"], **protocol.manifest()},
    )
    commitment = read(folder / "commitment.json")
    expected(
        folder / "commitment.json",
        {
            "time": commitment["time"],
            "inputs": protocol.hashes(
                folder, "registration.json", "prompts.json", "answers.json"
            ),
        },
    )
    start = read(folder / "start.json")
    if not isinstance(start["runtime"], str) or not start["runtime"]:
        raise ValueError("Missing model runtime")
    expected(
        folder / "start.json",
        {
            "time": start["time"],
            "runtime": start["runtime"],
            "model": protocol.MODEL,
            "digest": protocol.DIGEST,
            "commitment": protocol.digest(folder / "commitment.json"),
        },
    )
    seal = read(folder / "seal.json")
    expected(
        folder / "seal.json",
        {
            "time": seal["time"],
            "inputs": protocol.hashes(
                folder, "commitment.json", "start.json", "replies.json"
            ),
        },
    )
    signature = protocol.digest(folder / "seal.json")
    if folder.resolve() == protocol.DATA.resolve() and signature != PUBLISHED_SEAL:
        raise ValueError("Published study changed")
    last, closed = stamp(start["time"]), stamp(seal["time"])
    if not stamp(registration["time"]) <= stamp(commitment["time"]) <= last <= closed:
        raise ValueError("Registration must precede inference")

    sheet = read(folder / "answers.json")
    seed = sheet["seed"]
    if not re.fullmatch("[0-9a-f]{32}", seed):
        raise ValueError("Invalid study seed")
    trials = protocol.fresh(seed)
    if len(trials) != 108:
        raise ValueError("Incomplete schedule or reused receipt")
    expected(
        folder / "answers.json",
        {"seed": seed, "answers": [t["answer"] for t in trials]},
    )
    expected(folder / "prompts.json", [t["query"] for t in trials])

    replies = read(folder / "replies.json")
    if not isinstance(replies, list) or len(replies) != len(trials):
        raise ValueError("Expected one first response per query")
    for trial, reply in zip(trials, replies, strict=True):
        received = stamp(reply["received"])
        counts = ("elapsed", "load", "input", "output")
        if (
            set(reply)
            != {"started", "received", "done", "response", "prompt", "reason", *counts}
            or reply["prompt"] != checksum(trial["query"].encode())
            or not last <= stamp(reply["started"]) <= received <= closed
            or type(reply["done"]) is not bool
            or type(reply["response"]) is not str
            or any(type(reply[k]) is not int or reply[k] < 0 for k in counts)
            or not reply["elapsed"]
        ):
            raise ValueError("Invalid timing or response record")
        last = received
    return score.report(trials, replies, signature)


def verify(folder=protocol.DATA):
    report = inspect_trial(folder)
    expected(Path(folder) / "report.json", report)
    return report
