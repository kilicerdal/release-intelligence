"""Verify the frozen v4 evidence and reproduce the separate v4.1 analysis offline."""

import argparse
import json
from pathlib import Path
from xml.etree import ElementTree as ET

from artifacts import sha
from assurance.lab.accounting import grade, usage
from assurance.lab.benchmark import oracle, read_seal, summarize
from assurance.lab.models import MODELS
from assurance.lab.review import STUDY, TRIAL
from assurance.lab.scenarios import execute, scenario, variant
from assurance.replay import encoded

FILES = (
    "metrics.json",
    "oracle.json",
    "protocol.json",
    "seal.json",
    "predictions.json",
    "properties.json",
    "drill.json",
    "bands.json",
    "pit.xml",
    "observations.json",
    "bridge.json",
)
SUPPLEMENT = STUDY.with_name("v4.1")
SUPPLEMENT_FILES = ("replay.json", "bridge.json")


def historical():
    manifest = json.loads((STUDY / "manifest.json").read_bytes())
    files = {n: (STUDY / n).read_bytes() for n in FILES}
    if {name: sha(content) for name, content in files.items()} | {
        "pilot": sha(TRIAL.read_bytes())
    } != manifest:
        raise ValueError("Evidence changed. Verify the v4 archive.")
    protocol, rows = read_seal(STUDY)
    return manifest, files, protocol, rows


def export_bridge(observations):
    entries = {}
    for item in observations["examples"]:
        study = item["study"]
        evidence = item["evidence"]
        case = item["case"]
        request = study["request"]
        entries[str(case)] = {
            "case": case,
            "revision": item["revision"],
            "status": "Needs review"
            if evidence["reproduced"]
            else "Insufficient evidence",
            "diagnostic": request,
            "gaps": [request] if study["missing"] else [],
            "fields": evidence["runs"][0]["failed"],
            "artifact": evidence["artifact"],
            "link": f"evaluation/v4/observations.json#case-{case}",
        }
    return {"northstar": entries}


def replay(protocol, rows, files):
    # Both oracles exercise all eight probes against the in-memory HTTP app.
    original = {str(r["id"]): oracle(r["id"]) for r in rows}
    historical_metrics = summarize(protocol, rows, original, fixture="v4")
    if original != json.loads(files["oracle.json"]) or historical_metrics != json.loads(
        files["metrics.json"]
    ):
        raise ValueError("Historical replay differs from the v4 study")
    corrected = {str(r["id"]): oracle(r["id"], fixture="v4.1") for r in rows}
    result = summarize(protocol, rows, corrected, fixture="v4.1")
    changes = []
    for key, before in original.items():
        if before == corrected[key]:
            continue
        case = int(key)
        controls = []
        for name in ("high", "funds"):
            sample = scenario(name)
            controls.append(
                {
                    "test": name,
                    "input": sample.model_dump(),
                    "v4": execute(variant(case), sample),
                    "v4.1": execute(variant(case, isolated_overdraft=True), sample),
                }
            )
        changes.append({"case": case, "controls": controls})
    return {
        "fixture": result["fixture"],
        "source": "v4 sealed selections",
        "new_model_requests": 0,
        "original_usage": {name: usage(rows, name) for name in protocol["strategies"]},
        "original_grades": [
            {
                "case": row["id"],
                "grades": [
                    grade(row, method, original[str(row["id"])]["failures"])
                    for method in ("rules", *MODELS)
                ],
            }
            for row in rows
        ],
        "corrected_discoveries": {
            r["name"]: r["discoveries"] for r in result["methods"]
        },
        "corrected_oracle": corrected,
        "changes": changes,
    }


def supplement():
    _, files, protocol, rows = historical()
    exported = {
        "replay.json": encoded(replay(protocol, rows, files)),
        "bridge.json": encoded(export_bridge(json.loads(files["observations.json"]))),
    }
    digests = {name: sha(raw) for name, raw in exported.items()}
    digests["source_v4"] = sha((STUDY / "manifest.json").read_bytes())
    return {**exported, "manifest.json": encoded(digests)}


def verified_supplement():
    files = {name: (SUPPLEMENT / name).read_bytes() for name in SUPPLEMENT_FILES}
    digests = json.loads((SUPPLEMENT / "manifest.json").read_bytes())
    expected = {name: sha(raw) for name, raw in files.items()}
    expected["source_v4"] = sha((STUDY / "manifest.json").read_bytes())
    if digests != expected:
        raise ValueError("Evidence changed. Verify the v4.1 replay.")
    return files


def archive():
    manifest, files, _, _ = historical()
    extra = verified_supplement()
    mutations = [
        {
            "status": m.attrib["status"],
            "line": m.findtext("lineNumber"),
            "test": m.findtext("killingTest"),
            "change": m.findtext("description"),
        }
        for m in ET.fromstring(files["pit.xml"])
    ]
    return {
        "manifest": manifest,
        "study": json.loads(files["metrics.json"]),
        "audit": json.loads(extra["replay.json"]),
        "supplement": {name: sha(raw) for name, raw in extra.items()},
        "pit": mutations,
        **{
            k: json.loads(files[k + ".json"])
            for k in ["drill", "properties", "observations", "bands"]
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, help="Write a new copy to an unused directory"
    )
    out = parser.parse_args().output
    expected = supplement()
    if out:
        out.mkdir(exist_ok=False, parents=True)
        for name, raw in expected.items():
            (out / name).write_bytes(raw)
        print("Wrote offline replay to", out)
    elif any((SUPPLEMENT / name).read_bytes() != raw for name, raw in expected.items()):
        raise SystemExit("Reproduction differs from the v4.1 supplement")
    else:
        print(
            "Verified v4 study, v4.1 fixture replay and coverage export without model calls"
        )
