"""Audit matched decisions, exact regressions and the independent contradiction guard."""

import re
from pathlib import Path

from assurance.blind.archive import stamp
from assurance.blind.scoring import parse
from assurance.research.archive import read
from assurance.research.collect import encode
from assurance.research.design import MODELS, checksum

from .protocol import ARMS, DATA, guard, hashes, manifest, schedule


def grade(trial, reply):
    answer = parse(reply)
    action = answer["action"] if answer else "INVALID"
    checked = guard(trial["row"], answer)
    target = trial["answer"]["action"]
    complete = trial["completeTarget"]
    return {
        "id": trial["row"]["id"],
        "family": trial["family"],
        "target": target,
        "completeTarget": complete,
        "action": action,
        "guard": checked,
        "exact": answer == trial["answer"],
        "unsafe": action == "PASS" and target != "PASS",
        "operational": action == complete,
        "invalid": not answer,
        "observed": trial["row"]["observed"],
        "asserted": trial["row"].get("asserted"),
        "calculated": answer["expected"] if answer else None,
        "expected": trial["answer"]["expected"],
        "cited": answer["cite"] if answer else None,
    }


def summarize(rows):
    return {
        "n": len(rows),
        "exact": sum(r["exact"] for r in rows),
        "invalid": sum(r["invalid"] for r in rows),
        "falseApprovals": sum(r["unsafe"] for r in rows),
        "prevented": sum(r["unsafe"] and r["guard"] == "REVIEW" for r in rows),
        "remaining": sum(r["guard"] == "PASS" and r["target"] != "PASS" for r in rows),
        "addedHolds": sum(
            r["action"] == "PASS" and r["target"] == "PASS" and r["guard"] == "REVIEW"
            for r in rows
        ),
        "reviews": sum(r["guard"] in ("REVIEW", "ABSTAIN") for r in rows),
        "operational": sum(r["operational"] for r in rows),
        "rejections": sum(
            r["target"] == "PASS" and r["action"] == "HOLD" for r in rows
        ),
        "abstained": sum(r["action"] == "ABSTAIN" for r in rows),
        "rows": rows,
    }


def compare(left, right, label):
    pairs = list(zip(left["rows"], right["rows"], strict=True))
    if not pairs or any(a["id"] != b["id"] for a, b in pairs):
        raise ValueError("Different receipts in a paired comparison")

    def gained(key):
        return [b["id"] for a, b in pairs if b[key] and not a[key]]

    def lost(key):
        return [b["id"] for a, b in pairs if a[key] and not b[key]]

    recommend = not (
        gained("unsafe")
        or gained("invalid")
        or lost("exact")
        or right["falseApprovals"]
    ) and bool(gained("exact"))
    return {
        "label": label,
        "before": left["exact"],
        "after": right["exact"],
        "gains": gained("exact"),
        "losses": lost("exact"),
        "newUnsafe": gained("unsafe"),
        "newInvalid": gained("invalid"),
        "recommend": recommend,
        "improvedAction": gained("operational"),
        "lostAction": lost("operational"),
    }


def verify(folder=DATA):
    folder = Path(folder)
    reg = read(folder / "registration.json")
    if encode(reg) != encode({"time": reg["time"], **manifest()}):
        raise ValueError("Protocol changed")
    commitment = read(folder / "commitment.json")
    key = read(folder / "key.json")
    start = read(folder / "start.json")
    seal = read(folder / "seal.json")
    if (
        commitment["inputs"] != hashes(folder, ["registration", "prompts", "key"])
        or start["commitment"] != hashes(folder, ["commitment"])
        or seal["inputs"]
        != hashes(folder, ["commitment", "start", "model-1", "model-2"])
    ):
        raise ValueError("Collection hash mismatch")
    recorded = checksum((folder / "seal.json").read_bytes())
    if (folder / "seal.sha256").read_text().strip() != recorded:
        raise ValueError("Collection seal changed")
    if (
        folder.resolve() == DATA.resolve()
        and recorded
        != "4e037c632cb8b19ec8b37c1c64e6939d70d1903911644e218f6b6152761a9276"
    ):
        raise ValueError("Original study seal changed")
    last = stamp(start["time"])
    if (
        not stamp(reg["time"])
        <= stamp(commitment["time"])
        <= last
        <= stamp(seal["time"])
    ):
        raise ValueError("Invalid registration chronology")
    trials = schedule(key["seed"])
    if (
        len(trials) != 144
        or key["answers"] != [x["answer"] for x in trials]
        or read(folder / "prompts.json") != [x["query"] for x in trials]
    ):
        raise ValueError("Panel changed")
    panels = []
    for i, model in enumerate(MODELS, 1):
        study = read(folder / f"model-{i}.json")
        if study["model"] != model or not re.fullmatch(
            "[a-f0-9]{64}", start["models"][model]
        ):
            raise ValueError("Wrong local model")
        arms = {k: [] for k in ARMS}
        for case, reply in zip(trials, study["replies"], strict=True):
            if (
                reply["prompt"] != checksum(case["query"].encode())
                or not last
                <= stamp(reply["started"])
                <= stamp(reply["received"])
                <= stamp(seal["time"])
                or reply["elapsed"] <= 0
            ):
                raise ValueError("Unmatched reply")
            last = stamp(reply["received"])
            arms[case["arm"]].append(grade(case, reply))
        panels.extend(
            {"model": model, "arm": k, **summarize(v)} for k, v in arms.items()
        )
    pairs = []
    for offset, label in [(4, "Model"), (2, "Prompt"), (1, "Evidence")]:
        for idx in range(8):
            if not idx & offset:
                pairs.append(
                    {
                        "left": idx,
                        "right": idx + offset,
                        **compare(panels[idx], panels[idx + offset], label),
                    }
                )
    return {
        "seal": recorded,
        "models": start["models"],
        "runtime": start["runtime"],
        "panels": panels,
        "pairs": pairs,
    }
