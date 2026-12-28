"""Replay a seeded defect and its controls across real runtimes."""

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from analysis_engine import connect

from . import INTEGRATIONS
from .build import java_environment
from .events import crash_replay

IDS = ["9007199254740992", "9007199254740993"]


def check(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def sdk_replay(work):
    """Build the client exactly once, swap providers and keep the bytecode fixed."""
    src = INTEGRATIONS / "sdk"
    env = java_environment()

    def compile_java(*args):
        subprocess.run(
            ["javac", "--release", "17", *args], check=True, env=env, timeout=30
        )

    for version in ("v1", "v2", "repair"):
        compile_java("-d", work / version, src / version / "Payment.java")
    compile_java(
        "-classpath", work / "v1", "-d", work / "consumer", src / "Client.java"
    )
    client = work / "consumer/Client.class"
    original = client.read_bytes()
    states = {}
    for version in ("v1", "v2", "repair"):
        cp = os.pathsep.join([str(work / "consumer"), str(work / version)])
        reply = subprocess.run(
            ["java", "-cp", cp, "Client", *IDS],
            capture_output=True,
            text=True,
            env=env,
            timeout=15,
            check=False,
        )
        check(client.read_bytes() == original, "Client binary changed")
        if version == "v2":
            check(
                reply.returncode != 0
                and "java.lang.NoSuchMethodError" in reply.stderr
                and "ri.Payment.receipt(long)" in reply.stderr,
                "Changed provider did not exhibit the expected linkage failure",
            )
            states[version] = "NoSuchMethodError"
        else:
            check(
                reply.returncode == 0 and reply.stdout.splitlines() == IDS,
                "Provider changed the transaction IDs",
            )
            states[version] = reply.stdout.splitlines()
    return states


def reconcile(expected, api, displayed):
    """Keep multiplicity and attribution. A matching aggregate cannot clear a row."""
    errors = []
    if sorted(expected) != sorted(api):
        errors.append("database → API")
    if sorted(api) != sorted(displayed):
        errors.append("API → display")
    return errors


def formatted(rows):
    return [
        [str(k), account, f"${cents // 100}.{cents % 100:02d}"]
        for k, account, cents in rows
    ]


def receipts(ids):
    # TestClient is the in-process HTTP boundary. Only the resulting JSON crosses
    # into the browser. No application data or network connection is required.
    api = FastAPI()
    with connect() as db:
        db.execute(
            "CREATE TEMP TABLE ri_receipt (id bigint PRIMARY KEY, account text, cents integer) ON COMMIT DROP"
        )
        with db.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO pg_temp.ri_receipt VALUES (%s, %s, %s)",
                [(int(ids[0]), "A", 6000), (int(ids[1]), "B", 4000)],
            )
        snapshot = db.execute("SELECT * FROM pg_temp.ri_receipt ORDER BY id").fetchall()

        @api.get("/rows")
        def rows(changed: bool = False):
            records = db.execute(
                "SELECT id::text, account, cents FROM pg_temp.ri_receipt ORDER BY id"
            ).fetchall()
            return [
                {
                    "id": key,
                    "account": account,
                    "cents": records[-i - 1][2] if changed else cents,
                }
                for i, (key, account, cents) in enumerate(records)
            ]

        with TestClient(api) as client:
            body = {
                key: client.get("/rows", params={"changed": key == "changed"})
                .raise_for_status()
                .text
                for key in ("clean", "changed")
            }

    browser = subprocess.run(
        ["node", INTEGRATIONS / "receipts.cjs"],
        input=json.dumps(body),
        capture_output=True,
        text=True,
        timeout=50,
        check=True,
    )
    rendered = json.loads(browser.stdout)
    findings = {}
    for variant, displayed in rendered.items():
        data = json.loads(body["changed" if variant == "upstream" else "clean"])
        transport = formatted([(r["id"], r["account"], r["cents"]) for r in data])
        findings[variant] = reconcile(formatted(snapshot), transport, displayed)
    check(
        findings
        == {
            "clean": [],
            "swapped": ["API → display"],
            "numeric": ["API → display"],
            "upstream": ["database → API"],
        },
        "Could not locate the altered receipt",
    )
    check(
        [row[0] for row in rendered["numeric"]] == [ids[0], ids[0]]
        and [row[0] for row in rendered["clean"]] == ids,
        "Unexpected browser identity behavior",
    )
    return {"rendered": rendered, "findings": findings}


def accepted(original, spent, amount):
    return original > 0 and 0 <= spent <= original and 0 < amount <= original - spent


def property_replay():
    trials = {"accepted": 0, "rejected": 0, "relations": 0}
    values = st.integers(min_value=-100, max_value=1_000_000)

    @settings(
        max_examples=2000,
        deadline=None,
        database=None,
        derandomize=True,
        phases=[Phase.generate],
    )
    @given(values, values, values)
    def conservation(original, spent, amount):
        outcome = accepted(original, spent, amount)
        expected = spent >= 0 and amount > 0 and spent + amount <= original
        check(outcome == expected, "Refund exceeded the principal")
        trials["accepted" if outcome else "rejected"] += 1

    @settings(
        max_examples=1000,
        deadline=None,
        database=None,
        derandomize=True,
        phases=[Phase.generate],
    )
    @given(*(st.integers(1, 1_000_000) for _ in range(3)))
    def splitting(original, first, second):
        combined = accepted(original, 0, first + second)
        for a, b in ((first, second), (second, first)):
            check(
                combined == (accepted(original, 0, a) and accepted(original, a, b)),
                "Split changed outcome",
            )
        trials["relations"] += 1

    conservation()
    splitting()
    check(
        trials["accepted"] > 0
        and trials["rejected"] > 0
        and trials["accepted"] + trials["rejected"] == 2000
        and trials["relations"] == 1000,
        "Property trials incomplete",
    )
    # Avoid depending on Hypothesis' internal mix of valid and invalid draws.
    return {"conservation": 2000, "split": trials["relations"], "bothOutcomes": True}


def exercise(packet):
    with tempfile.TemporaryDirectory() as fresh:
        work = Path(fresh)
        sdk = sdk_replay(work)
        receipts_result = receipts(sdk["repair"])
        python = property_replay()
        unsafe = crash_replay(work / "unsafe.db", False)
        protected = crash_replay(work / "safe.db", True)
    check(
        unsafe == {"entries": 4, "cents": 10000, "acks": 1}
        and protected == {"entries": 1, "cents": 2500, "acks": 1},
        "Redelivery audit failed",
    )
    captions = [
        (
            "Java binary compatibility",
            "The boxed overload broke an already compiled consumer with NoSuchMethodError.",
            "Restoring the primitive overload let the identical binary read both receipts.",
        ),
        (
            "Payment identity",
            "Chromium collapsed two adjacent 64-bit IDs into one JavaScript number.",
            "Both IDs survived as strings from Java through Python, PostgreSQL and Chromium.",
        ),
        (
            "Generated refund checks",
            "jqwik and Hypothesis each exercised 2,000 principal, spend and amount triples.",
            "Valid and invalid outcomes were checked against an independent sum comparison.",
        ),
        (
            "Split refunds",
            "Two positive installments were reversed and then compared with a single refund.",
            "Each runtime checked 1,000 combinations in both orders.",
        ),
        (
            "Receipt reconciliation",
            "Two $100 totals concealed swapped $60 and $40 allocations.",
            "The row comparison located both an upstream swap and a display-only swap. Clean rows matched.",
        ),
        (
            "Commit before acknowledgement",
            "The worker stopped after committing $25. Three redeliveries produced four entries.",
            "An atomic receipt and statement write kept one $25 entry through the same replay.",
        ),
    ]
    return {
        "checks": [
            {
                "id": i,
                "title": title,
                "passed": True,
                "observation": observation,
                "control": control,
            }
            for i, (title, observation, control) in enumerate(captions, start=19)
        ],
        "sdk": sdk,
        "receipts": receipts_result,
        "hypothesis": python,
        "javaSource": packet["revision"],
        "junit": hashlib.sha256(packet["report"].encode()).hexdigest(),
        "delivery": {"unprotected": unsafe, "protected": protected},
    }
