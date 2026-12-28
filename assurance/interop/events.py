"""A durable statement write and a separate broker acknowledgement, in a private file."""

import os
import sqlite3
import subprocess
import sys
from pathlib import Path


def deliver(db, event, account, amount, deduplicate, *, crash=False):
    """Commit the statement effect before the broker receives its acknowledgement."""
    with db:
        if deduplicate:
            receipt = db.execute(
                "INSERT INTO receipts VALUES (?, ?, ?) ON CONFLICT(id) DO NOTHING",
                (event, account, amount),
            )
            if receipt.rowcount == 0:
                prior = db.execute(
                    "SELECT account, amount FROM receipts WHERE id=?", (event,)
                ).fetchone()
                if prior != (account, amount):
                    raise ValueError("Conflicting payload for an acknowledged identity")
            else:
                db.execute(
                    "INSERT INTO statement VALUES (?, ?, ?)", (event, account, amount)
                )
        else:
            db.execute(
                "INSERT INTO statement VALUES (?, ?, ?)", (event, account, amount)
            )
    if crash:
        # Only the isolated subprocess calls this branch. No shutdown hooks run.
        os._exit(75)
    with db:
        db.execute("INSERT OR IGNORE INTO acknowledgements VALUES (?)", (event,))


def setup(db):
    db.executescript(
        """
        CREATE TABLE statement (id TEXT, account TEXT, amount INTEGER);
        CREATE TABLE receipts (id TEXT PRIMARY KEY, account TEXT, amount INTEGER);
        CREATE TABLE acknowledgements (id TEXT PRIMARY KEY);
        """
    )


def crash_replay(path: Path, deduplicate: bool):
    with sqlite3.connect(path) as db:
        setup(db)
    db.close()
    child = subprocess.run(
        [
            sys.executable,
            str(Path(__file__).resolve()),
            str(path),
            str(int(deduplicate)),
        ],
        timeout=10,
        check=False,
    )
    with sqlite3.connect(path) as db:
        if (
            child.returncode != 75
            or db.execute("SELECT count(*) FROM acknowledgements").fetchone() != (0,)
            or db.execute("SELECT * FROM statement").fetchall()
            != [("evt-14", "A", 2500)]
        ):
            raise RuntimeError("Did not crash in the commit-to-acknowledgement window")
        for _ in range(3):
            deliver(db, "evt-14", "A", 2500, deduplicate)
        entries, cents = db.execute(
            "SELECT count(*), sum(amount) FROM statement"
        ).fetchone()
        acknowledgements = db.execute(
            "SELECT count(*) FROM acknowledgements"
        ).fetchone()[0]
    db.close()
    return {"entries": entries, "cents": cents, "acks": acknowledgements}


if __name__ == "__main__":
    with sqlite3.connect(sys.argv[1]) as connection:
        deliver(connection, "evt-14", "A", 2500, bool(int(sys.argv[2])), crash=True)
