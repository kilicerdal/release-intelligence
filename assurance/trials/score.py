"""Replay frozen Rainline probes and score every submitted slot the same way."""

import json
from datetime import datetime
from pathlib import Path

from . import contract as c

ROOT = Path(__file__).resolve().parents[2] / "evaluation/trials"
# Attributions reflect the actual collection channel. Manual labels cannot promote a reply to a recorded run.
LOCAL_NAMES = ("Qwen 2.5 Coder 3B", "Qwen 3.5 27B")
MANUAL_NAMES = ("ChatGPT", "Claude", "GitHub Copilot", "Codex", "Other local model")
MAX_BYTES = 4096


def distinct(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("Duplicate key")
        out[key] = value
    return out


def strict(text):
    return json.loads(text, object_pairs_hook=distinct)


def parse(text):
    if len(text.encode()) > MAX_BYTES:
        raise ValueError("Reply is over 4 KiB")
    try:
        obj = strict(text)
    except (RecursionError, ValueError) as exc:
        raise ValueError("Expected one JSON object with unique keys") from exc
    if (
        not isinstance(obj, dict)
        or set(obj) != {"trial", "answers"}
        or obj["trial"] != c.NAME
    ):
        raise ValueError("Unexpected fields or trial")
    picks = obj["answers"]
    if (
        not isinstance(picks, list)
        or len(picks) != len(c.EDITS)
        or any(p not in c.PICK for p in picks)
    ):
        raise ValueError("Expected eight choices from A–F or SAFE")
    return picks


def replay():
    observed = []
    for k, probe in c.PROBES.items():
        if c.run(0, probe) != c.EXPECTED[k]:
            raise ValueError("Reference does not match the registered expectation")
    for i, change in enumerate(c.EDITS, 1):
        outputs = {k: c.run(i, probe) for k, probe in c.PROBES.items()}
        failed = [k for k, r in outputs.items() if r != c.EXPECTED[k]]
        observed.append(
            {
                "id": i,
                "edit": change,
                "results": outputs,
                "accepted": failed or ["SAFE"],
            }
        )
    return observed


def grade(raw, cases):
    try:
        picks = parse(raw)
        issue = None
    except ValueError as exc:
        picks = [None] * len(cases)
        issue = str(exc)
    correct = [
        pick in case["accepted"] for pick, case in zip(picks, cases, strict=True)
    ]
    detected = sum(
        ok and "SAFE" not in case["accepted"]
        for ok, case in zip(correct, cases, strict=True)
    )
    return {
        "answers": picks,
        "issue": issue,
        "correct": correct,
        "points": sum(correct),
        "detected": detected,
        "controls": sum(correct) - detected,
    }


def read_json(path):
    return strict(path.read_text())


def validate_local(index, record, packet_hash, registered, closed):
    if record["model"] != c.MODELS[index] or record["packet_sha256"] != packet_hash:
        raise ValueError("Wrong local model or packet")
    if record["done"] is not True or record["reason"] != "stop" or not record["digest"]:
        raise ValueError("Incomplete recorded response")
    if (
        not registered
        <= datetime.fromisoformat(record["started"])
        <= datetime.fromisoformat(record["received"])
        <= closed
    ):
        raise ValueError("Local response outside collection window")
    if (
        any(
            type(record[k]) is not int or record[k] < 0
            for k in ("elapsed_ns", "input_tokens", "output_tokens", "load_ns")
        )
        or not 0 < record["elapsed_ns"]
        or record["load_ns"] > record["elapsed_ns"]
        or record["provider_charge_usd"] != 0
    ):
        raise ValueError("Invalid local telemetry")


def primary(folder):
    seal = read_json(folder / "seal.json")
    for file, expected in seal["sha256"].items():
        if (
            Path(file).name != file
            or c.digest((folder / file).read_bytes()) != expected
        ):
            raise ValueError(f"Inconsistent archived input {file}")
    required = {
        "registration.json",
        "packet.txt",
        "local-1.json",
        "local-2.json",
        "external.json",
    }
    if set(seal["sha256"]) != required:
        raise ValueError("Missing sealed input")
    protocol = read_json(folder / "registration.json")
    packet_hash = c.digest(c.packet().encode())
    if (
        protocol["contract_sha256"] != c.digest(Path(c.__file__).read_bytes())
        or protocol["packet_sha256"] != packet_hash
        or (folder / "packet.txt").read_bytes() != c.packet().encode()
        or protocol["scoring"] != c.SCORING
        or protocol["options"] != c.OPTIONS
        or protocol["models"] != list(c.MODELS)
        or protocol["trial"] != c.NAME
    ):
        raise ValueError("Registered design changed")
    opened = datetime.fromisoformat(protocol["registered"])
    closed = datetime.fromisoformat(seal["closed"])
    data = []
    for i, name in enumerate(LOCAL_NAMES):
        record = read_json(folder / f"local-{i + 1}.json")
        validate_local(i, record, packet_hash, opened, closed)
        data.append(
            {
                "name": name,
                "channel": "Ollama · local",
                "raw": record["response"],
                "elapsedMs": round(record["elapsed_ns"] / 1e6, 3),
                "loadMs": round(record["load_ns"] / 1e6, 3),
                "charge": 0,
                "input": record["input_tokens"],
                "output": record["output_tokens"],
            }
        )
    data += unmetered(read_json(folder / "external.json"), packet_hash, opened, closed)
    cases = replay()
    return {
        "trial": c.NAME,
        "registered": protocol["registered"],
        "closed": seal["closed"],
        "packetHash": packet_hash,
        "seal": c.digest((folder / "seal.json").read_bytes()),
        "packet": c.packet(),
        "rules": c.RULES,
        "baseline": c.BASE,
        "probes": c.PROBES,
        "expected": c.EXPECTED,
        "choices": c.PICK,
        "participants": list(MANUAL_NAMES),
        "faults": sum("SAFE" not in row["accepted"] for row in cases),
        "cases": cases,
        "runs": [{**row, **grade(row["raw"], cases)} for row in data],
    }


def unmetered(rows, packet_hash, opened, closed):
    seen = set()
    data = []
    for row in rows:
        name = row["name"]
        if (
            name in seen
            or not name
            or row["packet_sha256"] != packet_hash
            or not opened <= datetime.fromisoformat(row["saved_utc"]) <= closed
        ):
            raise ValueError("Unrecognized or duplicate attribution")
        seen.add(name)
        data.append(
            {
                "name": name,
                "channel": row["channel"],
                "raw": row["response"],
                "elapsedMs": None,
                "loadMs": None,
                "charge": None,
                "input": None,
                "output": None,
            }
        )
    return data


def append_cohort(
    folder, report, *, batch, prior_seal, prior_report, prior_time, count_key
):
    """Check the exact previous report, then add the new cohort under its own seal."""
    seal_path = folder / f"{batch}-seal.json"
    seal = read_json(seal_path)
    expected = {prior_seal, prior_report, f"{batch}.json"}
    if set(seal["sha256"]) != expected or any(
        c.digest((folder / file).read_bytes()) != seal["sha256"][file]
        for file in expected
    ):
        raise ValueError(f"{batch} inputs differ from recorded bytes")
    if report != read_json(folder / prior_report):
        raise ValueError(f"Earlier replay differs from {prior_report}")
    rows = unmetered(
        read_json(folder / f"{batch}.json"),
        report["packetHash"],
        datetime.fromisoformat(report[prior_time]),
        datetime.fromisoformat(seal["closed"]),
    )
    if not rows or {r["name"] for r in rows} & {r["name"] for r in report["runs"]}:
        raise ValueError("Missing follow-up or duplicate participant")
    report[count_key] = len(report["runs"])
    report[batch + "Closed"] = seal["closed"]
    report[batch + "Seal"] = c.digest(seal_path.read_bytes())
    report["runs"].extend({**row, **grade(row["raw"], report["cases"])} for row in rows)


def build(folder=ROOT):
    report = primary(folder)
    append_cohort(
        folder,
        report,
        batch="extension",
        prior_seal="seal.json",
        prior_report="primary.json",
        prior_time="closed",
        count_key="primaryRuns",
    )
    append_cohort(
        folder,
        report,
        batch="desktop",
        prior_seal="extension-seal.json",
        prior_report="browser.json",
        prior_time="extensionClosed",
        count_key="beforeDesktop",
    )
    return report
