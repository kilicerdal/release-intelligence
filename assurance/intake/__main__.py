"""Verify intake locally or read an existing GitHub workflow using a reviewed map."""

import argparse
import json
import os
from pathlib import Path
from subprocess import SubprocessError

from access import Identity
from analysis_engine import connect

from .evidence import Policy, canonical, decode
from .github import fetch
from .journal import open_review
from .verify import exercise, verify


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(required=True, dest="command")
    commands.add_parser("verify")
    commands.add_parser("exercise")
    for command in ("digest", "github"):
        parser = commands.add_parser(command)
        parser.add_argument(
            "policy", type=Path, help="Trusted map JSON, separate from PR files"
        )
        if command == "github":
            parser.add_argument("pr", type=int)
            parser.add_argument("run", type=int)
            parser.add_argument(
                "--record",
                action="store_true",
                help="Save a private review to the loopback demo",
            )
    args = cli.parse_args()
    if args.command == "verify":
        return verify()
    if args.command == "exercise":
        return exercise()
    try:
        policy = Policy.model_validate(decode(args.policy.read_bytes()))
        if args.command == "digest":
            return print(canonical(policy.model_dump()))
        if args.record and os.environ.get("RI_ACCESS_FILE"):
            cli.error("Local CLI writes require loopback demo mode")
        result = fetch(policy, args.pr, args.run)
    except (ValueError, OSError, SubprocessError):
        cli.error("Check the trusted policy, GitHub access and evidence provenance")
    if args.record:
        with connect() as db:
            ticket = open_review(db, Identity(), result)["id"]
        print(f"/intake?ticket={ticket}#review")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
