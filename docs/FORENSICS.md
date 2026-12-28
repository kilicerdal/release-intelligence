# Release forensics

Two workers read the same $100 balance. Each refund succeeds on its own. When the workers overlap, one credits $60 and the other credits $50. The two success responses cannot both be correct.

The [payment experiment](../assurance/forensics/payments.py) makes the overlap repeatable. The [test quality experiment](../assurance/forensics/quality.py) examines how poor assertions can conceal it. The [reproduction engine](../assurance/forensics/reproduction.py) records the experiment and isolates a separate test-order failure.

## Try it locally

From a prepared project checkout, run the following commands.

```sh
.venv/bin/python -m assurance.forensics
.venv/bin/python -m pytest -q tests/test_forensics.py tests/test_forensics_payments.py
```

The first command prints 18 paired observations with their evidence. Each `detected` flag verifies the injected failure and each `repaired` flag verifies the control. A successful experiment therefore includes deliberately bad transactions. The process exits unsuccessfully if a required observation fails.

The [incident room](http://127.0.0.1:3000/incident#dossier) presents the [short summaries](../evaluation/v8.0/forensics.json). The following commands generate the full replay in a fresh temporary directory and execute it with the Python standard library.

```sh
work=$(mktemp -d)
.venv/bin/python -m assurance.forensics --bundle "$work/experiment.zip"
.venv/bin/python -m zipfile -e "$work/experiment.zip" "$work/replay"
.venv/bin/python -I -S "$work/replay/replay.py"
```

The ZIP contains a fixed set of lab sources, the MIT license, instructions, exact inputs, observations and file checksums. Run source from a trusted checkout only. The checksum manifest detects changes to the files. The replay also recomputes the evidence and compares it with the supplied record. Someone who can change both the source and the manifest can change the experiment.

## v7.2 · When the tests change with the code

A synthetic fee rule applies 2.75% of the principal, rounds half up to a whole cent, then adds 35 cents. On a $100.20 payment the policy requires a $3.11 fee. The defective build truncates the fractional cent and charges $3.10. A test edit changes the expected fee to match.

| Processor | Original test | Edited test | Independent acceptance rule |
| --- | --- | --- | --- |
| Original | Pass | Fail | Pass |
| Candidate | Fail | Pass | Fail |

The diagonal looks green. The two other runs show what changed. This is evidence of inconsistent expectations. Establishing intent would require a human review of the requirement.

| Experiment | Evidence to inspect |
| --- | --- |
| 1 · Empty assertion | The runner reports success for an unconstrained interval. The coverage report lists every missing field. |
| 2 · Weakened assertion | Compare accepted integer intervals for fee, charged amount and response. Exact checks become ranges. |
| 3 · Masked regression | Compare both test versions against both processor versions and a separately fixed receipt. |
| 4 · Early return | The status check executes. An early return skips both monetary assertions. |
| 5 · Independent calculation | A decimal oracle checks the integer implementation on seven inputs including a half-cent tie. |
| 6 · Test history | Four controlled releases repeat three distinct fault types. The status probe catches one release. The full receipt catches all four and accepts all repairs. |

The probe records executed comparisons in trusted Python fixtures. Its interval logic covers exact and bounded integer assertions. The results describe these fixtures and do not authenticate external JUnit assertions. The test history is synthetic.

## v7.3 · Reproducing the failure

| Experiment | Evidence to inspect |
| --- | --- |
| 7 · Replay | Seed 7303 fixes the order of 100 payment tests. The archive includes the complete sequence so a reviewer can compare it with a fresh run. |
| 8 · Minimize | Delta debugging removes cases only when the exact failure signature survives. The search stops at two tests. All 100 singletons also pass, proving minimal length for this fixture. |
| 9 · Test order | `refund-in-euros` changes the fixture used by `statement-in-dollars`. Ten paired runs fail. Reverse order and ten isolated-fixture runs pass. |
| 10 · Environment | Four synthetic settings differ. Introducing and reverting each setting separately isolates the UTC offset as the reason for the previous day's date. |
| 11 · Concurrency | Two Python threads synchronize after reading the balance. A gate fixes the write order, then the experiment reverses it. |
| 12 · Package | The standalone replay validates the pinned order, schedule, evidence and all 18 paired observations without a server. |

The general minimizer seeks a sequence in which no single element can be removed while preserving the failure. It cannot guarantee a globally shortest example for arbitrary predicates. The environment comparison uses controlled settings. It leaves interactions unresolved when one setting cannot explain the change in both directions.

## v7.4 · Follow the money

Both requests fit individually. An independent sequential model enumerates both legal orders.

| Write order | Worker A response | Worker B response | Total credited |
| --- | ---: | ---: | ---: |
| A then B, stale reads | 200 | 200 | $110 |
| B then A, stale reads | 200 | 200 | $110 |
| A then B, atomic recheck | 200 | 409 | $60 |
| B then A, atomic recheck | 409 | 200 | $50 |
| Exact split, $60 then $40 | 200 | 200 | $100 |

The response codes come from a local in-memory handler. The experiment uses a barrier, a lock and a controlled first writer. It exercises a specific interleaving. The separate [PostgreSQL ledger tests](LEDGER.md) cover persistence and process recovery.

| Experiment | Evidence to inspect |
| --- | --- |
| 13 · Refund race | Compare both parallel reads, ordered writes, authorized responses and the final posted amount. |
| 14 · Double entry | A debit on one transfer offsets a credit on another. Per-transfer and per-currency checks identify both incomplete movements. |
| 15 · Beneficiary | Swap two equal credits. Both transfers balance, yet each credits the wrong account. |
| 16 · Authorization | Capture is valid from authorization up to the exclusive expiry instant. Exercise five instants including the boundary in another UTC offset. |
| 17 · Overlapping corrections | A provisional chargeback and a refund compete for one budget. Exercise both orders, duplicate references and an exact split. |
| 18 · Settlement deadline | A payment unresolved at 24 elapsed hours remains overdue in that snapshot. A subsequent posting appears as late in a later view. |

The limits, fees, deadlines and decisions are fictional Northstar test policies. All amounts use integer USD cents. No funds move and no external service receives a request.

## Reuse the checks

```python
from assurance.forensics.payments import RefundCase, refund

case = RefundCase(original=2500, requests=(1251, 1250), first=1)
assert refund(case, atomic=False)["refunded_cents"] == 2501
assert refund(case, atomic=True)["responses"] == [409, 200]
```

The [runner tests](../tests/test_forensics.py) include independent interval comparisons, property-based fee checks, failure minimization, standalone execution and evidence tampering. The [payment tests](../tests/test_forensics_payments.py) exercise both worker schedules, duplicate corrections, improper postings, invalid money and as-of reconstruction.
