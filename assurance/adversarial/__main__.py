"""Reproduce the frozen trial, or run a separate local practice collection."""

from argparse import ArgumentParser
from pathlib import Path

from .archive import ROOT, capture, register, verify
from .design import digest


def main():
    cli = ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="command", required=True)
    commands.add_parser("verify").add_argument(
        "directory", type=Path, nargs="?", default=ROOT
    )
    for name in ("register", "collect"):
        commands.add_parser(name).add_argument("directory", type=Path)
    args = cli.parse_args()
    if args.command == "register":
        register(args.directory)
        print(
            "Registration SHA-256",
            digest((args.directory / "registration.json").read_bytes()),
        )
        return
    report = (
        verify(args.directory) if args.command == "verify" else capture(args.directory)
    )
    if report["interruption"]:
        print("27B structured output unavailable · HTTP 501 · unscored")
    for run in report["runs"]:
        print(
            f"{run['name']} · {run['mode']} · {run['correct']}/{run['cases']} exact "
            f"· {run['unsafe']}/{run['unsupportedCases']} false support"
        )


if __name__ == "__main__":
    main()
