"""Rehearse restore on a private temporary socket without replacing the project DB."""

import argparse
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo

from analysis_engine import ROOT, connect
from scripts.localdb import socket_dir


def run(*cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)


def inventory(db):
    result = {}
    for table in [
        "analyses",
        "artifacts",
        "decisions",
        "recommendations",
        "jobs",
        "diagnostics",
        "review_targets",
        "review_cards",
        "intake_events",
    ]:
        if not db.execute("SELECT to_regclass(%s)", (table,)).fetchone()[0]:
            continue
        result[table] = db.execute(
            psycopg.sql.SQL(
                "SELECT count(*),md5(string_agg(to_jsonb(t)::text,',' ORDER BY to_jsonb(t)::text)) FROM {} t"
            ).format(psycopg.sql.Identifier(table))
        ).fetchone()
    if db.execute(
        "SELECT 1 FROM artifacts WHERE sha256<>encode(sha256(content),'hex') LIMIT 1"
    ).fetchone():
        raise RuntimeError("Artifact corruption detected")
    return result


def drill(serve=False):
    if os.environ.get("RI_DATABASE_URL"):
        raise RuntimeError("Restore rehearsal expects the dedicated local socket")
    os.umask(0o077)
    destination = ROOT / ".local/backups"
    destination.mkdir(exist_ok=True)
    path = destination / datetime.now(UTC).strftime("snapshot-%Y%m%dT%H%M%S%f.dump")
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        snapshot = db.execute("SELECT pg_export_snapshot()").fetchone()[0]
        expected = inventory(db)
        run(
            "pg_dump",
            "-h",
            str(socket_dir(ROOT)),
            "-p",
            "5432",
            "-U",
            "reviewer",
            "--snapshot",
            snapshot,
            "-Fc",
            "-f",
            str(path),
            "postgres",
        )
    print("Saved", path, flush=True)
    with tempfile.TemporaryDirectory(dir="/tmp", prefix="ri-drill-") as tmp:
        folder = Path(tmp) / "cluster"
        run(
            "initdb",
            "-D",
            str(folder),
            "-U",
            "reviewer",
            "--auth-local=trust",
            "--auth-host=reject",
            "--locale=C",
            "-E",
            "UTF8",
        )
        run(
            "pg_ctl",
            "-D",
            str(folder),
            "-l",
            str(folder / "log"),
            "-o",
            f"-h '' -k {tmp}",
            "start",
        )
        try:
            run(
                "pg_restore",
                "--single-transaction",
                "-h",
                tmp,
                "-U",
                "reviewer",
                "-d",
                "postgres",
                str(path),
            )
            url = make_conninfo(host=tmp, user="reviewer", dbname="postgres")
            with psycopg.connect(url) as restored:
                if inventory(restored) != expected:
                    raise RuntimeError("Restored tables differ")
            print(
                "Restore verified", {k: v[0] for k, v in expected.items()}, flush=True
            )
            if serve:
                os.environ["RI_DATABASE_URL"] = url
                run(sys.executable, "-m", "uvicorn", "server:app", "--port", "8120")
        finally:
            run("pg_ctl", "-D", str(folder), "stop", "-m", "fast")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument(
        "--serve",
        action="store_true",
        help="Serve disposable restored evidence for local walkthrough recording",
    )
    drill(cli.parse_args().serve)
