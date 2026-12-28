"""Replay recorded ledger evidence or run the full PostgreSQL drills."""

import argparse
import json

from .report import REPORT, build, expect, stored, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["verify", "run", "record"])
    mode = parser.parse_args().action
    if mode == "verify":
        verify(stored())
        print("Ledger replay passed offline with the recorded database observations.")
        return

    from .postgres import run_database

    result = build(run_database())
    if mode == "record":
        REPORT.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print("Recorded a new local ledger snapshot.")
    else:
        expect("live replay", result, stored())
        print(
            "PostgreSQL concurrency, crash recovery, routing and rollback matched the snapshot."
        )


if __name__ == "__main__":
    main()
