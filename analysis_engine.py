import difflib
import hashlib
import json
import os
from pathlib import Path

import psycopg

from intelligence import evaluate
from scripts.localdb import socket_dir

ROOT = Path(__file__).parent.resolve()
SOURCE = "bank/settlement.py"
INPUTS = [
    SOURCE,
    "observations.py",
    "assurance/proofs.py",
    "assurance/registry.py",
    "assurance/impact.py",
    "assurance/graph.json",
    "assurance/replay.py",
    "assurance/junit.py",
    "assurance/intake/junit.py",
    "assurance/review_index.py",
    "assurance/workspace.py",
    "assurance/investigation.py",
    "assurance/runner.py",
    "onboarding.py",
    "schema.sql",
    "bank/previous.py",
    "bank/repaired.py",
    "intelligence.py",
    "bank/observe.py",
    "tests/probe_timeout.py",
    "demo/settlement.before",
    "demo/requirements.json",
    "bank/api.py",
    "tests/test_bank.py",
    "e2e/bank.spec.ts",
    "app/portal/page.tsx",
    "app/assessment.ts",
    "app/release.tsx",
    "app/workspace-tools.tsx",
    "app/workspace-commands.ts",
    "app/style.css",
    "app/workspace.css",
    "analysis_engine.py",
    "scripts/localdb.py",
    "requirements.txt",
    "package-lock.json",
    "collect.py",
    "artifacts.py",
    "scripts/attachment_integrity.py",
    "github_import.py",
    "next.config.mjs",
    "app/layout.tsx",
    "server.py",
    "telemetry.py",
    "access.py",
    "playwright.config.ts",
]


def connect():
    """Use only the private socket or a deliberately selected project database."""
    if url := os.getenv("RI_DATABASE_URL"):
        # Never let a partial DSN fall back to an unrelated shell default.
        target = psycopg.conninfo.conninfo_to_dict(url)
        if not all(target.get(key) for key in ("host", "dbname", "user")):
            raise ValueError(
                "RI_DATABASE_URL requires an explicit host, database and user"
            )
        return psycopg.connect(url)
    return psycopg.connect(
        host=str(socket_dir(ROOT)), port=5432, dbname="postgres", user="reviewer"
    )


def digest():
    return hashlib.sha256(
        b"\0".join((ROOT / p).read_bytes() for p in INPUTS)
    ).hexdigest()


def evidence():
    before = (ROOT / "demo/settlement.before").read_text().splitlines()
    after = (ROOT / SOURCE).read_text().splitlines()
    changes = list(
        difflib.unified_diff(before, after, SOURCE, SOURCE, n=5, lineterm="")
    )
    if not changes:
        raise ValueError("Demo requires a settlement change")
    return {
        "revision": digest(),
        "diff": changes,
        "changed": [
            n + 1
            for op, _, _, start, end in difflib.SequenceMatcher(
                None, before, after, autojunk=False
            ).get_opcodes()
            if op != "equal"
            for n in range(start, end)
        ],
        "file": SOURCE,
        "requirements": json.loads((ROOT / "demo/requirements.json").read_text()),
    }


def assess(data, current, **kwargs):
    return evaluate(data, current, **kwargs)
