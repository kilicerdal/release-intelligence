"""Test the actual TypeScript implementation against the three Python providers."""

import json
import subprocess
from itertools import product

from fastapi import HTTPException

from assurance.replay import PROVIDERS


def reference(variant, amount, lost, retry):
    settle = PROVIDERS[variant]
    account = {"balance": 100000, "debits": []}
    payment = {"id": "p", "amount": amount, "attempts": 0, "state": "pending"}
    rows = [
        {
            "status": 0,
            "balance": 100000,
            "debits": 0,
            "posted": False,
            "state": "pending",
        }
    ]
    for i in range(lost + 1 if retry else 1):
        before = account["balance"]
        try:
            settle(account, payment, timeout=i < lost)
            status = 200
        except HTTPException as exc:
            status = exc.status_code
        rows.append(
            {
                "status": status,
                "balance": account["balance"],
                "debits": len(account["debits"]),
                "posted": before != account["balance"],
                "state": payment["state"],
            }
        )
        if status != 504:
            break
    return rows


def test_offline_scenarios_match_providers():
    amounts = [
        1,
        2500,
        24999,
        25000,
        25001,
        33333,
        33334,
        50000,
        50001,
        99999,
        100000,
        100001,
        1000000,
    ]
    cases = list(product(PROVIDERS, amounts, range(4), [False, True]))
    program = """
import {replay} from './app/studio/model.ts';
import {readFileSync} from 'node:fs';
const rows=JSON.parse(readFileSync(0,'utf8')).map(([variant, amount,lost,retry])=>
 replay({amount,lost,retry},variant));
console.log(JSON.stringify(rows));
"""
    actual = json.loads(
        subprocess.run(
            [
                "node",
                "--experimental-strip-types",
                "--input-type=module",
                "-e",
                program,
            ],
            text=True,
            input=json.dumps(cases),
            capture_output=True,
            check=True,
            timeout=15,
        ).stdout
    )
    for case, result in zip(cases, actual, strict=True):
        assert result == reference(*case), case
