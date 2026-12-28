"""Produce a minimal, read-only handoff for a selected assistant. No subprocess or API calls."""

import argparse
import json
from pathlib import Path

from assurance.lab.drafts import drafts
from assurance.lab.packets import NAMES, SOURCES, packet, validate
from assurance.lab.scenarios import scenario
from assurance.replay import encoded


def export(folder, case, product):
    item = packet(case)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "prompt.txt").write_text(item["prompt"])
    (folder / "schema.json").write_bytes(encoded(item["response_schema"]))
    (folder / "handoff.json").write_bytes(
        encoded(
            {
                "product": product,
                "case": case,
                "mode": "Manual input",
                "tools": "None requested",
                "revision": item["payload"]["revision"],
                "head": item["payload"]["head"],
                "pr": item["payload"]["pr"],
                "repo": item["payload"]["repo"],
                "omitted": item["omitted"],
                "prompt_sha256": item["fingerprint"],
            }
        )
    )
    return item["prompt"]


def check(folder, reply):
    handoff = json.loads((folder / "handoff.json").read_bytes())
    item = packet(handoff["case"])
    if (
        (folder / "prompt.txt").read_text() != item["prompt"]
        or item["fingerprint"] != handoff["prompt_sha256"]
        or any(
            handoff[k] != item["payload"][k] for k in ("repo", "pr", "head", "revision")
        )
        or handoff["product"] not in SOURCES
        or (folder / "schema.json").read_bytes() != encoded(item["response_schema"])
    ):
        raise ValueError("Handoff changed")
    if reply.stat().st_size > 4096:
        raise ValueError("Oversized reply")
    result = validate(reply.read_text(), item)
    if result["state"] == "Accepted":
        result["drafts"] = drafts(scenario(result["test"]))
    return {
        "origin": "Manual · unverified",
        "product": handoff["product"],
        "head": handoff["head"],
        "result": result,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--case", type=int, choices=NAMES, default=8)
    parser.add_argument("--product", choices=SOURCES, default="Codex")
    parser.add_argument("--reply", type=Path)
    args = parser.parse_args()
    if args.reply:
        print(json.dumps(check(args.folder, args.reply), indent=2))
    else:
        print(export(args.folder, args.case, args.product))
