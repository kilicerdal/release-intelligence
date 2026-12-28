"""Independently rerun an exported browser plan, including quarantine expiry."""

import json
import re
import subprocess
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from .collect import encode
from .design import checksum
from .suite import validate_plan


def day(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        raise ValueError("Expected an ISO calendar date")
    return date.fromisoformat(value)


def replay(document, report):
    if (
        not isinstance(document, dict)
        or set(document)
        != {
            "suite",
            "asOf",
            "strengthened",
            "quarantines",
            "plan",
        }
        or document["suite"] != checksum(encode(report["suite"]))
    ):
        raise ValueError("Expected a matching suite export")
    strengthened = document["strengthened"]
    rows = report["suite"]["tests"]
    today = day(document["asOf"])
    entries = document["quarantines"]
    if (
        type(strengthened) is not bool
        or not isinstance(entries, list)
        or len(entries) > len(rows)
    ):
        raise ValueError("Invalid plan options")
    available = {r["id"] for r in rows}
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != {
            "id",
            "owner",
            "reason",
            "created",
            "expires",
        }:
            raise ValueError("Invalid quarantine fields")
        key = entry["id"]
        if not isinstance(key, str) or key not in available or key in seen:
            raise ValueError("Unknown or duplicate probe")
        seen.add(key)
        for field, limit in (("owner", 64), ("reason", 240)):
            text = entry[field]
            if (
                not isinstance(text, str)
                or not text.strip()
                or not text.isprintable()
                or len(text) > limit
            ):
                raise ValueError("Quarantine needs an owner and reason")
        created = day(entry["created"])
        expires = day(entry["expires"])
        if not 1 <= (expires - created).days <= 30:
            raise ValueError("Expiry must be within 30 days")
        if created <= today < expires:
            available.remove(key)
    enabled = [
        {
            **row,
            "found": row["found"] + (row["additional"]["ids"] if strengthened else []),
        }
        for row in rows
        if row["id"] in available
    ]
    result = validate_plan(enabled, strengthened)
    if (
        not isinstance(document["plan"], dict)
        or set(result) != set(document["plan"])
        or any(encode(val) != encode(document["plan"][k]) for k, val in result.items())
    ):
        raise ValueError("Proposed plan differs from the executed minimum")
    return result


def sweep(report):
    """Compare the shipped browser planner with exact search and real executions."""
    suite = report["suite"]
    if len(suite["tests"]) > 14:
        raise ValueError("Exhaustive sweep is bounded to 14 probes")
    root = Path(__file__).resolve().parents[2]
    with TemporaryDirectory(prefix="ri-plans-") as folder:
        build = Path(folder) / "sweep.cjs"
        subprocess.run(
            [
                root / "node_modules/.bin/esbuild",
                Path(__file__).with_name("sweep.ts"),
                "--bundle",
                "--platform=node",
                "--log-level=error",
                f"--outfile={build}",
            ],
            check=True,
            timeout=30,
        )
        browser = subprocess.run(
            ["node", build], check=True, stdout=subprocess.PIPE, timeout=60
        )
    results = browser.stdout.splitlines()
    count = 2 ** len(suite["tests"])
    if len(results) != 2 * count:
        raise ValueError("Incomplete browser sweep")
    for strengthened in (False, True):
        rows = [
            {
                **row,
                "found": row["found"]
                + (row["additional"]["ids"] if strengthened else []),
            }
            for row in suite["tests"]
        ]
        original = suite["strengthened" if strengthened else "baseline"]
        for mask in range(count):
            enabled = [t for i, t in enumerate(rows) if not mask & (1 << i)]
            excluded = [t["id"] for i, t in enumerate(rows) if mask & (1 << i)]
            plan = validate_plan(enabled, strengthened)
            lost = [f for f in original["detected"] if f not in plan["detected"]]
            actual = json.loads(results[mask + strengthened * count])
            if actual != {"plan": plan, "excluded": excluded, "lost": lost}:
                raise ValueError(
                    f"Plan mismatch at mask {mask}, ID assertion {strengthened}"
                )
    return len(results)
