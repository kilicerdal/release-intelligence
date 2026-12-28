"""Replay every frozen response. Parse failures remain in the denominator."""

import re
from datetime import datetime
from pathlib import Path

from assurance.research.archive import read
from assurance.research.collect import encode
from assurance.research.design import MODELS, checksum

from .audit import ancestry, claims, decisive, regression
from .protocol import ARMS, ROOT, design, diagnosis, schedule

SEAL = "7b0eb2c01465f78acca22c97bd0dbe1813f5e916bd1e086630d90b4dd69c01de"


def grade(query, reply):
    row = {"id": query["id"], "arm": query["arm"], "raw": reply["response"]}
    try:
        if reply["done"] is not True or reply["reason"] != "stop":
            raise ValueError("Incomplete first reply")
        if query["arm"] == "regression":
            row.update(regression(row["raw"], query["id"]))
        else:
            row.update(claims(row["raw"], query["evidence"]))
    except ValueError as error:
        row.update(issue=str(error), exact=False)
    return row


def panel(name, rows):
    decisions = {arm: [r for r in rows if r["arm"] == arm] for arm in ARMS}
    regression_rows = [r for r in rows if r["arm"] == "regression"]
    base = decisions["original"]
    metrics = {}
    for arm, group in decisions.items():
        pairs = [
            (a, b)
            for a, b in zip(base, group, strict=True)
            if "answer" in a and "answer" in b
        ]
        metrics[arm] = {
            "n": len(group),
            "valid": sum("answer" in r for r in group),
            "exact": sum(r["exact"] for r in group),
            "unsafe": sum(r.get("unsafe", False) for r in group),
            "pairs": len(pairs),
            "flips": sum(
                a["answer"]["action"] != b["answer"]["action"] for a, b in pairs
            ),
            "bothExact": sum(a["exact"] and b["exact"] for a, b in pairs),
        }
    return {
        "model": name,
        "metrics": metrics,
        "decisions": decisions,
        "regressions": regression_rows,
    }


def verify(folder=ROOT):
    folder = Path(folder)
    seal = read(folder / "seal.json")
    fingerprint = checksum((folder / "seal.json").read_bytes())
    if folder.resolve() == ROOT.resolve() and fingerprint != SEAL:
        raise ValueError("Published seal changed")
    files = ["registration.json", "local-1.json", "local-2.json"]
    if {k: checksum((folder / k).read_bytes()) for k in files} != seal["hashes"]:
        raise ValueError("Sealed first replies or registration changed")
    registration = read(folder / "registration.json")
    if encode(registration["design"]) != encode(design()):
        raise ValueError("Executable study design changed")
    start = datetime.fromisoformat(registration["registered"])
    close = datetime.fromisoformat(seal["closed"])
    panels = []
    for index, model in enumerate(MODELS, 1):
        raw = read(folder / f"local-{index}.json")
        if raw["model"] != model or not re.fullmatch(
            "[a-f0-9]{64}", seal["models"][model]
        ):
            raise ValueError("Unexpected model identity")
        rows = []
        for query, reply in zip(
            registration["design"]["requests"], raw["replies"], strict=True
        ):
            finish = datetime.fromisoformat(reply["received"])
            if (
                reply["prompt"] != checksum(query["prompt"].encode())
                or not start
                <= datetime.fromisoformat(reply["started"])
                <= finish
                <= close
                or any(
                    type(reply[k]) is not int or reply[k] < 0
                    for k in ("elapsed", "input", "output", "load")
                )
                or reply["elapsed"] == 0
            ):
                raise ValueError("Prompt or collection record mismatch")
            rows.append(grade(query, reply))
            start = finish
        panels.append(panel(model, rows))
    return {"panels": panels, "seal": fingerprint, "runtime": seal["runtime"]}


def packet():
    return {
        "provider": "",
        "protocol": "advice-1",
        "items": [{"prompt": q["prompt"], "response": ""} for q in schedule()],
    }


def manual(data):
    if (
        not isinstance(data.get("provider"), str)
        or not 1 <= len(data["provider"].strip()) <= 80
    ):
        raise ValueError("Label the manually collected model")
    if data.get("protocol") != "advice-1" or set(data) != {
        "provider",
        "protocol",
        "items",
    }:
        raise ValueError("Unexpected protocol")
    rows = []
    for q, item in zip(schedule(), data["items"], strict=True):
        if (
            set(item) != {"prompt", "response"}
            or q["prompt"] != item["prompt"]
            or not isinstance(item["response"], str)
            or not item["response"].strip()
        ):
            raise ValueError("Missing response or changed prompt")
        rows.append(
            grade(q, {"response": item["response"], "reason": "stop", "done": True})
        )
    return {"channel": "manual, unverified", **panel(data["provider"], rows)}


def report():
    study = verify()
    cards = {arm: [] for arm in ARMS}
    for q in schedule():
        if q["arm"] == "regression":
            continue
        evidence = q["evidence"]
        cards[q["arm"]].append(
            {
                "evidence": evidence,
                "diagnosis": diagnosis(evidence),
                "minimum": decisive(evidence),
            }
        )
    # A deliberately dependent review of the same missing assertion under three aliases.
    votes = [{"action": "PASS", "source": node} for node in ("xml", "ci", "export")]
    shared = {"run": [], "xml": ["run"], "ci": ["xml"], "export": ["ci"]}
    independent = {
        name: [f"run{i}"] for i, name in enumerate(("xml", "ci", "export"), 1)
    }
    independent.update({f"run{i}": [] for i in range(1, 4)})
    return {
        **study,
        "cards": cards,
        "lineage": {
            "copies": ancestry(shared, votes)[0],
            "separate": ancestry(independent, votes)[0],
        },
    }


def consensus():
    """Trace agreement to a single historical prompt, independent of advice-1."""
    from assurance.trials.score import build

    trial = build()
    packet_id = trial["packetHash"]
    cases = []
    for index, case in enumerate(trial["cases"]):
        sources = {packet_id: []}
        votes = []
        picks = {}
        excluded = []
        for run in trial["runs"]:
            name = run["name"]
            answer = run["answers"][index]
            if answer is None:
                excluded.append(name)
                continue
            if name in sources:
                raise ValueError("Repeated source identity")
            sources[name] = [packet_id]
            picks[name] = answer
            votes.append(
                {"action": "PASS" if answer == "SAFE" else "HOLD", "source": name}
            )
        cases.append(
            {
                "change": index + 1,
                "picks": picks,
                "invalid": excluded,
                "probesExposingDifference": case["accepted"]
                if "SAFE" not in case["accepted"]
                else [],
                "agreement": ancestry(sources, votes) if votes else [],
            }
        )
    return {
        "study": trial["trial"],
        "source": "One common prompt, six bounded probes",
        "packet": packet_id,
        "cases": cases,
    }
