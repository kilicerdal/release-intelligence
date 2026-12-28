"""Replay known green gaps with and without the missing exact-balance option."""

import json
from pathlib import Path

from assurance.selection import plan


def retrospective():
    study = Path("evaluation/holdout")
    rows = json.loads((study / "predictions.json").read_text())["records"]
    selected = []
    for r in rows:
        if not r["next"]:
            continue
        done = [t["name"] for t in r["tests"]]
        original = ["timeout", "normal", "funds", "replay"]
        picks = [
            plan([r["change"]], dict.fromkeys(names, 1), 1, 1, done, required=names)[
                "selected"
            ][0]
            for names in (original, [*original, "exact"])
        ]
        selected.append((str(r["id"]), r["next"], *picks))
    labels = json.loads((study / "oracle.json").read_text())
    hits = [
        sum(
            ("exact balance" if row[i] == "exact" else row[i]) in labels[row[0]]
            for row in selected
        )
        for i in range(1, 4)
    ]
    return {
        "cases": len(selected),
        "original": hits[0],
        "ranking_only": hits[1],
        "ranking_and_expanded_catalog": hits[2],
        "choices": selected,
    }


if __name__ == "__main__":
    print(json.dumps(retrospective(), indent=2))
