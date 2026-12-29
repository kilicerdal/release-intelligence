"""Reconstruct and verify the public v15.0.0 receipts. No GitHub access required."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if not __package__:
    sys.path.insert(0, str(ROOT))
from scripts import check_executions as records

EVIDENCE = ROOT / "evaluation/publication"
RELEASE = "f0d3af7b179fd6f16b4abcc362679bebe92146d592c834f94881e0744cdbf70e"
INTAKE = "b28468ab44ea249b025c9f510b44f712a6c2a41425522ab954a9683be70f7447"


def pinned(name, expected):
    data = records.read(EVIDENCE / name)
    records.require(
        records.digest(data) == expected, f"Changed publication record: {name}"
    )
    return data


def recount(name, run, inventory):
    summary = pinned(name + "-summary.json", run["summary"])
    recovery = pinned(name + "-recovery.json", run["recovery"])
    # The GitHub and local runs produced identical anonymous test inventories.
    # Restore the exact CI envelope and compare its digest BEFORE recounting.
    cases = records.canonical(
        {
            "schema": records.SCHEMA,
            "summary_sha256": run["summary"],
            "runs": {"ci": inventory},
        }
    )
    records.require(records.digest(cases) == run["cases"], "Different hosted case file")
    records.verify(
        cases,
        summary,
        recovery=recovery,
        commit=run["commit"],
        run_id=run["id"],
        attempt=run["attempt"],
    )
    return records.parse(summary)["runs"]["ci"]["passed"]


def verify():
    info = records.parse(pinned("release.json", RELEASE))
    pinned("intake.json", INTAKE)
    inventory = records.parse(records.read(ROOT / "evaluation/v15.0/executions.json"))[
        "runs"
    ]["full"]
    records.require(
        info["commit"] == info["runs"]["main"]["commit"], "Main commit mismatch"
    )
    for name, run in info["runs"].items():
        count = recount(name, run, inventory)
        print(
            f"{name} · {run['commit'][:8]} · run {run['id']} / attempt {run['attempt']} · {count:,} passed · recovery matched"
        )
    manifest = pinned("assets.txt", info["manifest"]).decode()
    digests = {
        file: digest
        for digest, file in re.findall(
            r"^([a-f0-9]{64})  ([\w.-]+)$", manifest, re.MULTILINE
        )
    }
    records.require(
        len(digests) + 1 == info["downloads"]
        and digests["Release-Intelligence-v15.0.0.html"] == info["html"],
        "Release manifest and deployed HTML disagree",
    )
    # All direct download links must point to the files actually published.
    links = re.findall(
        r"https://github\.com/kilicerdal/release-intelligence/releases/download/v15\.0\.0/([\w.-]+)",
        (ROOT / "docs/RELEASE15.md").read_text(),
    )
    records.require(
        sorted(links) == sorted([*digests, "SHA256SUMS"]), "Unexpected download list"
    )
    print(
        f"{info['tag']} · {info['downloads']} release files · historical HTML and manifest agree"
    )
    print(
        "This checks archived records. It does not contact GitHub or re-execute the original tests."
    )


if __name__ == "__main__":
    verify()
