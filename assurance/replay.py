"""Controlled local requests. No code or commands are accepted from a PR."""

import difflib
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from time import perf_counter

from fastapi import HTTPException
from fastapi.testclient import TestClient

from analysis_engine import ROOT
from artifacts import sha, store_run
from assurance import registry
from assurance.impact import SOURCE, analyze, contract
from assurance.proofs import FIELDS, Proof
from bank.api import create_bank
from bank.previous import settle as stable
from bank.repaired import settle as corrected
from bank.settlement import settle as original
from observations import SETTLE

PROVIDERS = {"original": original, "stable": stable, "repaired": corrected}
SOURCES = {
    "original": "bank/settlement.py",
    "stable": "bank/previous.py",
    "repaired": "bank/repaired.py",
}
CASES = [
    ("timeout", 2500),
    ("timeout", 50000),
    ("high", 50001),
    ("high", 99999),
    ("high", 100000),
    ("funds", 100001),
    ("exact", 100000),
    ("replay", 2500),
    ("repeat", 2500),
    ("normal", 2500),
]


def start(client, amount):
    account = "/accounts/" + client.post("/accounts").raise_for_status().json()["id"]
    payment = (
        client.post(account + "/payments", json={"amount": amount})
        .raise_for_status()
        .json()["id"]
    )
    return account, payment


def exercise(client, scenario, amount):
    start_time = perf_counter()
    account, payment = start(client, amount)
    path = f"{account}/payments/{payment}/settle"
    calls = []
    for timeout in {
        "replay": [False, False],
        "normal": [False],
        "exact": [False],
        "repeat": [True, True, False],
    }.get(scenario, [True, False]):
        res = client.post(path, params={"timeout": timeout})
        if res.status_code == 200 and (
            not contract(res.json(), 200, amount) or res.json()["id"] != payment
        ):
            raise ValueError("Provider response contract mismatch")
        calls.append({"payment": 1, "timeout": timeout, "status": res.status_code})
    final = client.get(account).raise_for_status().json()
    proof = Proof(
        name=f"{scenario}_{amount}",
        scenario=scenario,
        amount=amount,
        source="assurance/replay.py · exercise",
        payment=1,
        calls=calls,
        balance=final["balance"],
        debits=len(final["debits"]),
        state=final["transfers"][payment]["state"],
        checked=list(FIELDS),
    )
    return proof.result(duration=round(perf_counter() - start_time, 5))


def race(client):
    account, payment = start(client, 2500)
    path = f"{account}/payments/{payment}/settle"
    assert client.post(path + "?timeout=true").status_code == 504
    with ThreadPoolExecutor(4) as pool:
        statuses = list(pool.map(lambda _: client.post(path).status_code, range(4)))
    other = client.post(account + "/payments", json={"amount": 2500}).json()["id"]
    assert other != payment
    client.post(f"{account}/payments/{other}/settle").raise_for_status()
    final = client.get(account).json()
    return {
        "statuses": statuses,
        "balance": final["balance"],
        "debits": len(final["debits"]),
        "states": sorted(t["state"] for t in final["transfers"].values()),
    }


def rules(_observations=None, *, scope=registry.INDEX):
    result = json.loads((ROOT / "demo/requirements.json").read_text())
    result[0][3] = (
        "A retry after lost confirmation must settle the same payment with exactly one debit and the correct balance."
    )
    result.insert(
        1,
        [
            "SET-105",
            "Exact balance",
            "Critical",
            "A first payment equal to the available funds must settle with zero remaining.",
            "bank/settlement.py",
            "Settle payment",
            SETTLE,
            [],
        ],
    )
    for row in result:
        if row[0].startswith("SET-"):
            row[7] = registry.links(row[0], scope)
    return result


def encoded(value):
    return json.dumps(value, sort_keys=True, indent=2).encode()


def prepare(version, number=185):
    start_time = perf_counter()
    required = registry.manifest()
    req = rules()
    with TestClient(create_bank(PROVIDERS[version])) as client:
        tests = [exercise(client, *case) for case in CASES]
    changes = [{"path": "bank/settlement.py", "status": "modified"}]
    impact = analyze(changes, req)
    before = (
        ROOT / SOURCES["stable" if version == "original" else "original"]
    ).read_text()
    after = (ROOT / SOURCES[version]).read_text()
    diff = list(
        difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            "a/bank/settlement.py",
            "b/bank/settlement.py",
            lineterm="",
        )
    )
    files = {
        "requirements.json": encoded(req),
        "registry.json": encoded(required),
        "settlement.diff": ("\n".join(diff) + "\n").encode(),
        "graph.json": SOURCE.read_bytes(),
        "assertions.json": encoded(tests),
        "changes.json": encoded(changes),
    }
    files["sources.json"] = encoded(
        {
            name: (ROOT / name).read_text()
            for name in [
                SOURCES[version],
                "bank/api.py",
                "assurance/proofs.py",
                "assurance/registry.py",
                "assurance/replay.py",
                "assurance/impact.py",
                "intelligence.py",
            ]
        }
    )
    revision = sha(
        files["sources.json"] + files["requirements.json"] + files["graph.json"]
    )
    files["run.json"] = encoded(
        {
            "variant": version,
            "revision": revision,
            "number": number,
            "base": sha(before.encode()),
            "ended": datetime.now(UTC).isoformat(),
            "collector": "replay-3",
        }
    )
    data = dict(
        custom={
            "repo": "northstar/transactions",
            "number": number,
            "branch": "fix/reconcile",
            "title": "Reconcile timed-out payments",
        },
        **json.loads(files["run.json"]),
        file="bank/settlement.py",
        diff=diff,
        requirements=req,
        registry=required,
        tests=tests,
        complete=True,
        assurance=True,
        impact=impact,
        ingest_ms=round((perf_counter() - start_time) * 1000, 2),
    )
    return data, files


def save(version, number=185):
    data, files = prepare(version, number)
    return store_run(data, files, "recovery", sha(files["run.json"]))[0]


def strict(account, transfer, timeout=False):
    if transfer["amount"] == account["balance"] and not transfer["attempts"]:
        raise HTTPException(409, "Insufficient funds")
    return corrected(account, transfer, timeout)


def controls():
    with TestClient(create_bank(strict)) as client:
        return exercise(client, "exact", 100000)


if __name__ == "__main__":
    for variant in PROVIDERS:
        print(variant, save(variant))
