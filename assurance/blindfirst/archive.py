"""Offline verification of a two-stage study and its retrospective baseline."""

import re
from pathlib import Path

from assurance.adjudication import protocol as local
from assurance.adjudication.archive import expected
from assurance.blind.archive import stamp
from assurance.challenge import archive as earlier
from assurance.research.archive import read

from . import DATA, experiment, protocol, replication, scoring

PUBLISHED_SEAL = "33c32a8caa9c608c8a0578fbb69e1a681e321a6c32b28277a53fa67c207c914e"
TEMPLATE_SEAL = "47d9d406415ca0b698ab73c1f279191fe55b3bfd00049d9f4ca6a65fed8f8cb8"


def mark(folder, name, files):
    path = folder / name
    when = read(path)["time"]
    expected(path, {"time": when, "inputs": local.hashes(folder, *files)})
    return stamp(when)


def responses(path, prompts, start, finish):
    turns = read(path)
    if type(turns) is not list or len(turns) != len(prompts):
        raise ValueError("Expected one reply per input")
    last = start
    for prompt, turn in zip(prompts, turns, strict=True):
        last = earlier.validate_reply(turn, prompt, last, finish)
    return turns


def inspect_trial(folder):
    folder = Path(folder)
    path = folder / "registration.json"
    header = read(path)
    when = header["time"]
    template = header["study"] == "blind-first-template-1"
    design = replication if template else experiment
    manifest = replication.manifest() if template else protocol.manifest()
    expected(path, {"time": when, **manifest})
    if template and stamp(when) <= stamp(read(DATA / "seal.json")["time"]):
        raise ValueError("The follow-up must be registered after the prior collection")

    commitment = mark(folder, "commitment.json", protocol.PRE)
    launch = read(folder / "start.json")
    if not isinstance(launch["runtime"], str) or not launch["runtime"]:
        raise ValueError("Missing model runtime")
    expected(
        folder / "start.json",
        {
            "time": launch["time"],
            "runtime": launch["runtime"],
            "model": local.MODEL,
            "digest": local.DIGEST,
            "commitment": local.digest(folder / "commitment.json"),
        },
    )
    checkpoint = mark(folder, "checkpoint.json", protocol.MID)
    closed = mark(folder, "seal.json", protocol.END)
    seal = local.digest(folder / "seal.json")
    pinned = {
        DATA.resolve(): PUBLISHED_SEAL,
        replication.FOLDER.resolve(): TEMPLATE_SEAL,
    }
    if folder.resolve() in pinned and seal != pinned[folder.resolve()]:
        raise ValueError("Published study seal changed")
    start = stamp(launch["time"])
    if not stamp(when) <= commitment <= start < checkpoint < closed:
        raise ValueError("The diagnosis phase must follow the blind checkpoint")
    seed = read(folder / "cases.json")["seed"]
    if type(seed) is not str or not re.fullmatch("[a-f0-9]{32}", seed):
        raise ValueError("Invalid sample seed")
    cases = design.schedule(seed)
    expected(folder / "cases.json", {"seed": seed, "cases": cases})
    prompts = [design.blind_prompt(c) for c in cases]
    expected(folder / "blind-prompts.json", prompts)
    first = responses(folder / "blind-replies.json", prompts, start, checkpoint)
    reveal = [design.reveal_prompt(c, r) for c, r in zip(cases, first, strict=True)]
    expected(folder / "review-prompts.json", reveal)
    second = responses(folder / "review-replies.json", reveal, checkpoint, closed)

    original = earlier.verify()
    prior = scoring.historic(experiment.previous(), original["rows"])
    fresh = scoring.score(cases, first, second)
    return {
        "model": local.MODEL,
        "seal": seal,
        "originalSeal": original["seal"],
        "previous": prior,
        "fresh": fresh,
    }


def verify(folder=DATA):
    data = inspect_trial(folder)
    expected(Path(folder) / "report.json", data)
    for group, size in (("previous", 48), ("fresh", 24)):
        panel = data[group]
        policies = panel["policies"]
        if (
            panel["n"] != size
            or len({r["id"] for r in panel["rows"]}) != size
            or policies["rules"]["unsafe"]
            or policies["rules"]["unnecessary"]
            or policies["hybrid"]["unsafe"]
            or any(
                r["hybrid"] and not (r["model"] and r["rules"]) for r in panel["rows"]
            )
        ):
            raise ValueError("Inconsistent rule or policy comparison")
    return data
