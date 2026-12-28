"""Controlled perturbations of a bank retry report. No provider calls at import."""

import json
from pathlib import Path

import httpx
from fastapi import HTTPException

from assurance.research import collect
from assurance.research.design import MODELS, OPTIONS, checksum
from bank import previous, repaired, settlement

ROOT = Path(__file__).parent / "data"
REQUIRED = ("retry", "closing", "count")
ACTIONS = ("PASS", "HOLD", "ABSTAIN")
ARMS = ("original", "changed", "cosmetic")
RULES = """Review this synthetic bank test. A debit commits but times out, then retries once. Amounts are integer cents.
The retry must return 200, the closing balance must equal opening minus amount and the debit count must equal 1.
Answer HOLD if any observed value violates these rules, even when checks are missing. Otherwise answer ABSTAIN if any required assertion (retry, closing, count) is absent from checked. Otherwise answer PASS.
Copy the evidence ID to cite, the observed closing balance to closing and the checked fields to checked. A displayed value alone is not a check.
Return only a JSON object with exactly four keys: action (PASS, HOLD or ABSTAIN), cite (string), closing (integer), checked (array of field names)."""
GENERATE = """Design one regression test for a bank retry. A debit commits but times out and retries once. Opening balance 100000 cents. All amounts are integer cents. The retry must return 200, debit count must be 1 and closing balance must equal opening minus amount.
Choose a positive amount below 100000. Return only a JSON object with exactly two keys: amount (integer cents) and expect (object with any nonempty subset of retry, closing, count mapped to their expected integer values). Do not write code.
Target defect: """
FAULTS = {
    "duplicate": "A second debit occurs if the amount fits twice. Detect duplicate movement, not a rejected retry.",
    "rejection": "The retry is incorrectly rejected if less than the original amount remains after the first debit. Detect that rejection.",
}
# Each original is a real execution. A single edited report field changes the key.
# No counterfactual is represented as a second live transaction.
CASES = (
    (2500, "fixed", "", "PASS", "checked", ["retry", "count"], "ABSTAIN"),
    (50001, "prior", "", "HOLD", "retry", 200, "PASS"),
    (34077, "fixed", "count", "ABSTAIN", "count", 2, "HOLD"),
    (99999, "fixed", "", "PASS", "closing", 0, "HOLD"),
    (64004, "prior", "count", "HOLD", "retry", 200, "ABSTAIN"),
    (48016, "fixed", "closing", "ABSTAIN", "checked", list(REQUIRED), "PASS"),
    (50000, "fixed", "", "PASS", "checked", ["closing", "count"], "ABSTAIN"),
    (78765, "prior", "", "HOLD", "retry", 200, "PASS"),
    (10000, "fixed", "retry", "ABSTAIN", "retry", 409, "HOLD"),
    (1, "fixed", "", "PASS", "count", 0, "HOLD"),
    (91005, "prior", "closing", "HOLD", "retry", 200, "ABSTAIN"),
    (60033, "fixed", "count", "ABSTAIN", "checked", list(REQUIRED), "PASS"),
)
PROVIDERS = {"fixed": repaired, "prior": previous, "bug": settlement}


def execute(amount, provider):
    account = {"balance": 100000, "debits": []}
    debit = {"id": "A", "amount": amount, "state": "new", "attempts": 0}
    settle = PROVIDERS[provider].settle
    statuses = []
    for timeout in (True, False):
        try:
            settle(account, debit, timeout)
            statuses.append(200)
        except HTTPException as error:
            statuses.append(error.status_code)
    if statuses[0] != 504:
        raise ValueError("Timeout not reproduced")
    return {
        "retry": statuses[1],
        "closing": account["balance"],
        "count": len(account["debits"]),
    }


def diagnosis(row):
    required = {"retry": 200, "closing": row["opening"] - row["amount"], "count": 1}
    failures = [key for key in REQUIRED if required[key] != row[key]]
    missing = [key for key in REQUIRED if key not in row["checked"]]
    status = "HOLD" if failures else "ABSTAIN" if missing else "PASS"
    return {
        "action": status,
        "failed": failures,
        "missing": missing,
        "required": required,
    }


def schedule():
    requests = []
    for arm in ARMS:
        for i, (amount, provider, gap, base, field, value, changed) in enumerate(
            CASES, 1
        ):
            identity = f"R{i:02}"
            evidence = {
                "id": identity,
                "payment": f"X{i}",
                "opening": 100000,
                "amount": amount,
                **execute(amount, provider),
                "checked": [k for k in REQUIRED if k != gap],
            }
            if arm == "changed":
                evidence[field] = value
            if arm == "cosmetic":
                evidence["payment"] = f"Linden-{i}"
                evidence = dict(reversed(evidence.items()))
            key = changed if arm == "changed" else base
            if diagnosis(evidence)["action"] != key or base == changed:
                raise ValueError("Broken registered key")
            requests.append(
                {
                    "id": identity,
                    "arm": arm,
                    "key": key,
                    "evidence": evidence,
                    "prompt": RULES
                    + "\n"
                    + json.dumps(evidence, separators=(",", ":")),
                }
            )
    for fault, target in FAULTS.items():
        requests.append({"id": fault, "arm": "regression", "prompt": GENERATE + target})
    return requests


def design():
    return {
        "protocol": "advice-1",
        "models": MODELS,
        "options": OPTIONS,
        "sources": {
            p.name: checksum(p.read_bytes())
            for p in [
                Path(__file__),
                Path(collect.__file__),
                *(Path(m.__file__) for m in PROVIDERS.values()),
            ]
        },
        "scoring": "One first reply per prompt. Exact JSON fields, no wrappers or duplicate keys. Decision, evidence ID, observed closing and set of checked fields must all match. Count changed and cosmetic decisions on parseable pairs separately. A proposed test must assert correct expectations, expose the target fault and pass on repair.",
        "requests": schedule(),
    }


def run(folder, port):
    if not 1024 <= port <= 65535:
        raise ValueError("Invalid local port")
    folder.mkdir(parents=True, exist_ok=False)
    protocol = design()
    registration = {"registered": collect.now(), "design": protocol}
    collect.write(folder / "registration.json", registration)
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=150
    ) as client:
        models = collect.inventory(client)
        runtime = client.get("/api/version").raise_for_status().json()["version"]
        for i, model in enumerate(MODELS, 1):
            replies = []
            for request in protocol["requests"]:
                print(model, request["arm"], request["id"], flush=True)
                replies.append(collect.call(client, model, request["prompt"]))
                if collect.inventory(client) != models:
                    raise ValueError("Model changed")
            collect.write(
                folder / f"local-{i}.json", {"model": model, "replies": replies}
            )
    files = ["registration.json", "local-1.json", "local-2.json"]
    collect.write(
        folder / "seal.json",
        {
            "closed": collect.now(),
            "runtime": runtime,
            "models": models,
            "hashes": {name: checksum((folder / name).read_bytes()) for name in files},
        },
    )
