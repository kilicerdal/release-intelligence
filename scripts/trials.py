"""Verify archived Rainline inputs or grade a local practice reply offline."""

import argparse
import json
from pathlib import Path

from assurance.trials import score
from assurance.trials.contract import digest

SEAL = "99a1ba40041a611b0ccadd35be91975be137d24e514eab6f7c2e07ec83693ac9"
EXTENSION_SEAL = "36eede6d1051f64ce6ac71ebc00b53a2f427d20a46b87a0ea5d1e83ebfaad4b1"
DESKTOP_SEAL = "8834ba24fcc23e2f3ffc840c8fdfb68d842128bfa44a943e651795d19a556731"


def verify(folder=score.ROOT):
    if digest((folder / "desktop-seal.json").read_bytes()) != DESKTOP_SEAL:
        raise ValueError("Desktop seal changed")
    if digest((folder / "extension-seal.json").read_bytes()) != EXTENSION_SEAL:
        raise ValueError("Extension seal changed")
    if digest((folder / "seal.json").read_bytes()) != SEAL:
        raise ValueError("Input seal changed")
    expected = score.build(folder)
    if score.read_json(folder / "report.json") != expected:
        raise ValueError("Stored Rainline output differs from replay")
    return expected


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cmds = cli.add_subparsers(dest="command", required=True)
    cmds.add_parser("verify")
    check = cmds.add_parser("grade")
    check.add_argument("reply", type=Path)
    check.add_argument("--label", choices=score.MANUAL_NAMES, required=True)
    args = cli.parse_args()
    data = verify()
    if args.command == "verify":
        print(
            f"Rainline · {len(data['runs'])} responses, {len(data['cases'])} changes × {len(data['probes'])} probes verified offline"
        )
    else:
        with args.reply.open("rb") as source:
            body = source.read(score.MAX_BYTES + 1)
        if len(body) > score.MAX_BYTES:
            cli.error("Reply is over 4 KiB")
        try:
            raw = body.decode()
        except UnicodeDecodeError:
            cli.error("Use a UTF-8 JSON reply")
        result = score.grade(raw, data["cases"])
        print(
            json.dumps(
                {"unverified_label": args.label, "practice": True, **result}, indent=2
            )
        )
        if result["issue"]:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
