"""Preview reviewed dependencies for local commits, without checking out the branch."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from assurance.impact import analyze
from assurance.replay import rules


def inspect(repo, base, head):
    for sha in (base, head):
        if not re.fullmatch("[0-9a-f]{40}", sha):
            raise ValueError("Pass full commit IDs")
    raw = subprocess.check_output(
        [
            "git",
            "-C",
            str(repo),
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--name-status",
            "-z",
            "-M",
            base,
            head,
            "--",
        ]
    )
    parts = iter(raw.decode().split("\0")[:-1])
    changes = []
    for status in parts:
        row = {
            "status": {"R": "renamed", "M": "modified", "D": "deleted", "A": "added"}[
                status[0]
            ]
        }
        if status.startswith("R"):
            row["previous"] = next(parts)
        row["path"] = next(parts)
        changes.append(row)
    return {
        "base": base,
        "head": head,
        "changes": changes,
        "impact": analyze(changes, rules([])),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repository", type=Path)
    parser.add_argument("base")
    parser.add_argument("head")
    args = parser.parse_args()
    print(json.dumps(inspect(args.repository, args.base, args.head), indent=2))
