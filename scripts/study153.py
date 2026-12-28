"""Reconstruct the compact AI dashboard exclusively from verified first replies."""

import argparse
import json
from pathlib import Path

from assurance.counsel import compare
from scripts import blind144, trials

OUTPUT = Path(__file__).resolve().parents[1] / "app/ai-evaluation/evidence.json"


def example(rows, predicate):
    hits = [(arm, row) for arm, row in rows if predicate(row)]
    arm, first = hits[0]
    keys = ("id", "target", "action", "asserted", "calculated", "expected", "guard")
    return {
        "count": len(hits),
        "arm": arm,
        **{key: first[key] for key in keys},
    }


def study():
    rain = trials.verify()
    arms = ("Initial", "Browser follow-up", "Desktop follow-up")
    participants = []
    for index, run in enumerate(rain["runs"]):
        cohort = int(index >= rain["primaryRuns"]) + int(index >= rain["beforeDesktop"])
        participants.append(
            {
                "cohort": arms[cohort],
                "name": run["name"],
                "channel": run["channel"],
                "answers": run["answers"],
                "issue": run["issue"],
                "score": run["points"],
            }
        )
    cases = []
    for case in rain["cases"]:
        pos = case["id"] - 1
        votes = [r["answers"][pos] for r in participants if not r["issue"]]
        cases.append(
            {
                **case,
                "split": len(set(votes)) > 1,
            }
        )
    recorded = compare.verify()
    rows = [
        (panel["arm"], row)
        for panel in recorded["panels"]
        if panel["model"] == blind144.MODEL
        for row in panel["rows"]
        if not row["invalid"]
    ]
    return {
        "rain": {
            "rule": rain["rules"],
            "probes": rain["probes"],
            "expected": rain["expected"],
            "participants": participants,
            "cases": cases,
        },
        "paired": {
            "n": len(rows),
            "missing": example(
                rows, lambda r: r["action"] == "PASS" and r["asserted"] is None
            ),
            "unsupported": example(
                rows, lambda r: r["action"] == "PASS" and r["asserted"] is False
            ),
            "arithmetic": example(rows, lambda r: r["calculated"] != r["expected"]),
        },
    }


def verify():
    actual = blind144.read(OUTPUT)
    if json.dumps(study(), sort_keys=True) != json.dumps(actual, sort_keys=True):
        raise ValueError("AI dashboard data differs from the verified trials")
    report = blind144.analyze(blind144.DATA)
    if (blind144.DATA / "report.json").read_text() != blind144.encode(report):
        raise ValueError("Blind study report differs from its raw observations")
    return actual, report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    if cli.parse_args().write:
        OUTPUT.write_text(json.dumps(study(), ensure_ascii=False, indent=2) + "\n")
    data, report = verify()
    print(
        "Verified",
        len(data["rain"]["participants"]),
        "recorded batches,",
        data["paired"]["n"],
        "paired answers and",
        len(report["rows"]),
        "blind decisions",
    )


if __name__ == "__main__":
    main()
