"""Replay bounded histories or repeat the isolated PostgreSQL and service trials."""

import argparse

from .report import DEST, OBSERVATIONS, REPORT, TRACES, build, encoded, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser(
        "verify", help="Replay histories and audit stored database observations"
    )
    commands.add_parser(
        "live", help="Repeat service interruptions and compare fresh data"
    )
    commands.add_parser(
        "record", help="Replace stored observations from an isolated live run"
    )
    replay = commands.add_parser("schedule", help="Replay one overlapping write order")
    replay.add_argument(
        "amounts",
        type=int,
        nargs="+",
        help="One to four positive amounts in cents, identified as A, B, C and D",
    )
    replay.add_argument("--order", required=True, help="Write order, e.g. BAC")
    args = parser.parse_args()
    command = args.command
    if command == "schedule":
        from .schedules import replay_one

        try:
            print(encoded(replay_one(args.amounts, args.order)), end="")
        except ValueError as exc:
            parser.error(str(exc))
        return
    live = None
    if command != "verify":
        from .observations import capture

        live = capture()
    if command == "record":
        report, traces = build(live)
        DEST.mkdir(parents=True, exist_ok=True)
        OBSERVATIONS.write_text(encoded(live))
        TRACES.write_text(encoded(traces))
        REPORT.write_text(encoded(report))
    data = verify(live)
    scope = "live" if live else "recorded"
    print(
        f"{data['schedules']['orders']} threaded schedules · {len(data['identity']['scenarios'])} identity checks · {len(data['migrations'])} {scope} migrations · {len(data['services'])} {scope} service interruptions"
    )


if __name__ == "__main__":
    main()
