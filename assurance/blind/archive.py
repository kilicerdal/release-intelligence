"""Rebuild each prompt and answer, verify collection order, and rescore offline."""

import re
from datetime import datetime
from pathlib import Path

from assurance.research.archive import read
from assurance.research.collect import encode
from assurance.research.design import MODELS, checksum

from .collection import digests, manifest
from .design import schedule
from .regressions import audit
from .scoring import score

ROOT = Path(__file__).resolve().parents[2] / "evaluation" / "v8.4" / "blind"
PUBLISHED_SEAL = "2e61dfc850d64a30530ddb1f5121b90ab2d3f447b620ec8ab98b03320ad114d0"


def stamp(value):
    date = datetime.fromisoformat(value)
    if not date.tzinfo:
        raise ValueError("Missing timezone")
    return date


def verify(folder=ROOT):
    folder = Path(folder)
    published = folder.resolve() == ROOT.resolve()
    seal = read(folder / "seal.json")
    digest = checksum((folder / "seal.json").read_bytes())
    if published and digest != PUBLISHED_SEAL:
        raise ValueError("Published seal changed")
    if seal["hashes"] != digests(
        folder, ["commitment.json", "start.json", "local-1.json", "local-2.json"]
    ):
        raise ValueError("Collection hash mismatch")
    commitment = read(folder / "commitment.json")
    if commitment["hashes"] != digests(
        folder, ["registration.json", "prompts.json", "answers.json"]
    ):
        raise ValueError("Precollection commitment mismatch")
    reg = read(folder / "registration.json")
    if encode(reg) != encode({"registered": reg["registered"], **manifest()}):
        raise ValueError("Registered design changed")
    start = read(folder / "start.json")
    last = stamp(start["started"])
    closed = stamp(seal["closed"])
    if (
        start["commitment"] != checksum((folder / "commitment.json").read_bytes())
        or not stamp(reg["registered"]) <= stamp(commitment["frozen"]) <= last <= closed
        or not start["runtime"]
        or set(start["models"]) != set(MODELS)
    ):
        raise ValueError("Study start or timing mismatch")

    sheet = read(folder / "answers.json")
    seed = sheet["seed"]
    if not re.fullmatch("[a-f0-9]{32}", seed):
        raise ValueError("Malformed sample seed")
    prompts, answers = schedule(seed)
    if (
        encode(sheet) != encode({"seed": seed, "answers": answers})
        or encode(prompts) != (folder / "prompts.json").read_bytes()
    ):
        raise ValueError("Generated prompt or key changed")

    panels = []
    for index, model in enumerate(MODELS, 1):
        panel = read(folder / f"local-{index}.json")
        if panel["model"] != model or not re.fullmatch(
            "[a-f0-9]{64}", start["models"][model]
        ):
            raise ValueError("Unexpected model identity")
        replies = panel["replies"]
        for prompt, reply in zip(prompts, replies, strict=True):
            received = stamp(reply["received"])
            if (
                reply["prompt"] != checksum(prompt.encode())
                or not last <= stamp(reply["started"]) <= received <= closed
                or type(reply["done"]) is not bool
                or type(reply["response"]) is not str
                or any(
                    type(reply[k]) is not int or reply[k] < 0
                    for k in ("input", "output", "elapsed", "load")
                )
                or not reply["elapsed"]
            ):
                raise ValueError("Unexpected prompt, order or response record")
            last = received
        result = score(answers, replies)
        panels.append(
            {
                "model": model,
                "groups": result["groups"],
                "actions": [
                    (row["reply"] or {}).get("action") for row in result["rows"]
                ],
                "exact": [row["exact"] for row in result["rows"]],
            }
        )

    report = {
        "seal": digest,
        "runtime": start["runtime"],
        "prompts": len(prompts),
        "panels": panels,
        "regressions": audit(),
    }
    if published and encode(report) != (folder / "report.json").read_bytes():
        raise ValueError("Published report differs from replay")
    return report
