"""Reconstruct the study from its frozen source, one-shot calls and exact file bytes."""

import re
from pathlib import Path

from assurance.adjudication import protocol as local
from assurance.adjudication.archive import expected
from assurance.blind.archive import stamp
from assurance.research.archive import read
from assurance.research.design import checksum

from . import DATA, design, protocol, score

PUBLISHED_SEAL = "6aeb8cd844c038be04ee50cd348fbe27e13c3c132f2dffad2c6576d23ff6450a"


def validate_reply(turn, query, last, closed):
    counters = {"elapsed", "load", "input", "output"}
    if not isinstance(turn, dict) or set(turn) != {
        "started",
        "received",
        "done",
        "reason",
        "response",
        "prompt",
        *counters,
    }:
        raise ValueError("Incomplete response record")
    if turn["prompt"] != checksum(query.encode()):
        raise ValueError("Response does not belong to this prompt")
    sent, received = stamp(turn["started"]), stamp(turn["received"])
    if not last <= sent <= received <= closed:
        raise ValueError("Unexpected response order")
    if (
        type(turn["done"]) is not bool
        or type(turn["response"]) is not str
        or turn["reason"] is not None
        and type(turn["reason"]) is not str
        or any(type(turn[k]) is not int or turn[k] < 0 for k in counters)
        or turn["elapsed"] == 0
    ):
        raise ValueError("Invalid response metadata")
    return received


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
            "inputs": local.hashes(
                folder, "registration.json", "prompts.json", "cases.json"
            ),
        },
    )
    start = read(folder / "start.json")
    if not isinstance(start["runtime"], str) or not start["runtime"]:
        raise ValueError("Missing runtime identity")
    expected(
        folder / "start.json",
        {
            "time": start["time"],
            "runtime": start["runtime"],
            "model": local.MODEL,
            "digest": local.DIGEST,
            "commitment": local.digest(folder / "commitment.json"),
        },
    )
    seal = read(folder / "seal.json")
    expected(
        folder / "seal.json",
        {
            "time": seal["time"],
            "inputs": local.hashes(
                folder, "commitment.json", "start.json", "replies.json"
            ),
        },
    )
    signature = local.digest(folder / "seal.json")
    if folder.resolve() == DATA.resolve() and signature != PUBLISHED_SEAL:
        raise ValueError("The original collection seal changed")
    last, closed = stamp(start["time"]), stamp(seal["time"])
    if not stamp(registration["time"]) <= stamp(commitment["time"]) <= last <= closed:
        raise ValueError("Protocol must be registered before inference")
    sheet = read(folder / "cases.json")
    seed = sheet["seed"]
    if not isinstance(seed, str) or not re.fullmatch("[0-9a-f]{32}", seed):
        raise ValueError("Invalid sampling seed")
    cases = design.schedule(seed)
    prompts = [design.query(case) for case in cases]
    if len(cases) != 48 or len({case["id"] for case in cases}) != 48:
        raise ValueError("Duplicate or missing charge")
    expected(folder / "cases.json", {"seed": seed, "cases": cases})
    expected(folder / "prompts.json", prompts)
    replies = read(folder / "replies.json")
    if not isinstance(replies, list) or len(replies) != len(prompts):
        raise ValueError("Expected one first reply per prompt")
    for query, turn in zip(prompts, replies, strict=True):
        last = validate_reply(turn, query, last, closed)
    return score.report(cases, replies, local.MODEL, signature)


def verify(folder=DATA):
    data = inspect_trial(folder)
    expected(Path(folder) / "report.json", data)
    if (
        len(data["controls"]) != 16
        or any(
            not row["triple"] or row["before"] != "PASS" or row["after"] != "REVIEW"
            for row in data["controls"]
        )
        or data["after"]["unsafe"] != 0
        or data["before"]["validApprovals"] != data["after"]["validApprovals"]
        or any(r["after"] == "PASS" and r["before"] != "PASS" for r in data["rows"])
    ):
        raise ValueError("Independent calculation failed a safety control")
    return data
