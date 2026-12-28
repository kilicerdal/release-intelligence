# When both builds agree on the wrong refund

A successful refund still owes the customer a credit. Remove every second approved posting from both builds and 4,990 orders are short by a total of **$253,274.10**. The earlier comparison saw two matching responses and no cap breaches. It cleared the repair.

The [regression test](../tests/test_rollout_oracle.py) injects that fault into the payment service in memory. The first missing posting is on order 2. The replay pauses, the sequential probe fails, the enforced CLI blocks, and repair verification refuses to attest the result. No payment leaves the simulation.

## How to check it

Run these commands after [native setup](../README.md#native-setup).

```sh
.venv/bin/python -m pytest -q tests/test_rollout_oracle.py tests/test_rollout_qualification.py
./ri metrics
.venv/bin/python -m assurance.rollout verify
```

The CLI recomputes [the recorded evidence](../evaluation/v8.4/rollout-metrics.json). Verification compares that evidence and the [v8.0 replay](../evaluation/v8.0/rollout.json) against fresh executions. It also reruns two installed package suites.

## What counts as a correct order

The [oracle](../assurance/rollout/oracle.py) receives the original principal and requests in their prescribed write order. It has no service, version or previous result as an input. Each positive request fits if its amount plus the previously approved credits stays within the original payment. A rejection leaves that approved prefix unchanged.

| Request on a $100 payment | Status | Ordered credits after the request |
| --- | ---: | --- |
| $60 | 200 | $60 |
| $50 | 409 | $60 |
| $40 | 200 | $60, $40 |

Both the stable build and the build under review must independently match all receipt statuses and all ordered credits in integer cents. A missing, duplicated, resized or reordered credit fails, even if the sum is unchanged. A discrepancy on both sides counts once per order. The CLI reports the number of reference and release failures separately.

The scheduled replay covers 10,000 unique, consecutive order IDs. Missing orders or an absent cohort invalidate the run. A wave with no failures needs both cohorts before it can continue. One mismatch pauses it. The 1% aggregate alarm is reported independently of that decision.

The prescribed order makes a deterministic oracle possible. For genuinely simultaneous requests, [the threaded experiment](DECISIONS_V8.md#the-minimum-proof) checks alternative legal write orders. Reordering two equal credit amounts is indistinguishable without posting identities. The correction journal models only excess credit beyond the cap. A zero residual does not resolve a missing or misordered credit. Invalid posting values block the review and appear in `unpriced_orders`. They are excluded from the monetary totals.

## What the benchmark measures

The workload design fixes ten unsafe order IDs in the candidate. All ten exercise one race, PAYMENT-482. The stable and repaired runs are negative controls. The [measurement code](../assurance/rollout/qualification.py) holds those labels separately from the service and the oracle. Each suite sees every order in each version.

| Version | Unsafe / total | False approvals, short suite | False approvals, full suite | False rejections, full suite | Defects missed, short / full |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stable | 0 / 10,000 | 0 | 0 | 0 | 0 / 0 |
| Candidate | 10 / 10,000 | 10 | 0 | 0 | 1 / 0 |
| Repair | 0 / 10,000 | 0 | 0 | 0 | 0 / 0 |

The short suite counts receipts and checks single requests and sequential orders. The full suite adds concurrency and the cap. Independent replay matched the full suite on these inputs. These counts describe a seeded exercise. No production failure rates or customer losses were measured.

* **Order counts** use the plural fields in the JSON. A false approval clears a seeded unsafe order. A false rejection flags an order labeled safe.
* **Release decisions** use the singular flags. One flagged order blocks the version. A release-level false approval requires an unsafe version with no flags.
* **Escaped defects** count distinct faults. PAYMENT-482 escapes if none of its ten affected orders is detected. A flag on an unrelated safe order could block the release while still missing the fault.

## Checking the checks

[Policy mutations](../assurance/rollout/mutations.py) force each of nine conditions on and off in isolated copies of the production functions. These cover discrepancies on either side, rollout actions, verdicts and exit codes. Each original function must first satisfy a literal decision table. All 18 variants changed at least one expected answer. The recorded input and both outputs make each detection reproducible. This is a targeted mutation set.

[Property tests](../tests/test_rollout_oracle.py) vary request sequences, invalid amounts, principal, cohort coverage and the position of a discrepancy. [Packet properties](../tests/test_rollout_qualification.py) vary JUnit ordering, severity and outcomes. An unassigned failure always blocks. Imported evidence alone never earns a zero enforcement exit code.

Before promotion, each generated test runs against three service observations and targeted corruptions. The independent oracle checks both the frozen case and each verdict. Across all eight tests, 46 corruptions were rejected. The suite also writes the eight files into a temporary directory and invokes pytest on each release. Five fail on the candidate and three valid controls pass. All eight pass on stable and repair. The generator accepts only a local scenario number.
