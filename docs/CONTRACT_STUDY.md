# Dispatch · Can an existing courier client still send and read messages?

**The frozen v5.0 RC2 checker identified all 24 breaking changes and cleared all 24 compatible changes on the first run.** Eight additional cases required manual review by design. Each received exactly one **Review** verdict.

The [earlier regression](INDEPENDENT.md) revisited 186 known examples after a repair. Dispatch used fresh synthetic examples written after that repair. Both [checker files](../evaluation/independent/current/manifest.json) and the validator version were unchanged. The benchmark addresses a narrower question than general API compatibility. Can the checker reason about requests **and** responses when the sender can emit only a finite set of messages?

[Scoring plan](../evaluation/contract-study/protocol.json) · [Input pairs](../evaluation/contract-study/cases.json) · [Business answers](../evaluation/contract-study/answers.json) · [Recorded verdicts](../evaluation/contract-study/predictions.json) · [Report](../evaluation/contract-study/report.json)

| Changed message | Breaks identified directly | Compatible changes cleared | Missed breaks | False alarms |
| --- | ---: | ---: | ---: | ---: |
| Request | 12 / 12 | 12 / 12 | 0 | 0 |
| Response | 12 / 12 | 12 / 12 | 0 | 0 |

Each scored example required exactly one correct verdict. A manual review cannot earn credit for identifying a break. In strict mode either a break or a review flags a change. Flagging a compatible change counts as a false alarm. The run produced no comparison errors.

## Walk through a delivery

A refrigerated parcel travels with a sensor that suppresses readings below −5 °C. The warehouse accepts readings from −5 through 3 °C. The side that sends the reading changes the compatibility question.

| Case | Sending rule | Receiving rule | Decision |
| --- | --- | --- | --- |
| Request `17fe01aa7d64` | The old client lists −6, −5 and 3, with a minimum of −5. | The new server accepts −5 through 3. | **Compatible.** The client can send only −5 and 3. |
| Response `1465069a047d` | The new server lists −8, 4 and −4, with a minimum of −5. | The old client accepts −5 through 3. | **Breaking.** The server can send 4. The old client rejects it. |

For the second case the [answer key](../evaluation/contract-study/answers.json) records `excluded: [0]` for −8 and `rejected: [1]` for 4. Positions start at zero. The key comes from [ordinary Python predicates](../assurance/contract_study/fixtures.py) written separately from the validator. They evaluate each sender value against the business rules without invoking the checker or a schema library.

Each of the twelve families contributes one compatible and one breaking example in each direction. They cover parcel weight, fees, Unicode labels, mixed priority codes, bin lists, nested dimensions, closed zone records, optional notifications, manifest equality, text references, temperature filters and signed scan lists. The eight separate policy checks cover composition, unsupported keywords, empty sender domains and unknown dialects in each direction.

## What the record establishes

The local run on December 27, 2026 used three stages. Times are UTC.

1. **05:58:56** · The [seal](../evaluation/contract-study/seal.json) fixed the cases, answers, scoring plan, generator, comparator, validator version and [scoring code](../assurance/contract_study/study.py). Its SHA-256 was recorded before the first comparison.
2. **05:59:12** · The prediction process passed each pair of OpenAPI documents to the checker and saved every verdict. The [prediction record](../evaluation/contract-study/predicted.json) links those bytes to the seal. This process did not import the business predicates or load the answer key.
3. **05:59:22** · A separate process joined the answers to all predictions. The [scoring record](../evaluation/contract-study/scored.json) ties the report to the prediction record. The [verifier](../assurance/contract_study/__main__.py) pins the final fingerprint, checks the sequence and reconstructs every case and expected outcome.

These fingerprints identify changes relative to the recorded files. The project controlled the clock, fixtures and scoring. No outside evaluator held the key or certified the dates. The examples deliberately exercise known supported rules, some families share schemas and the sample is balanced by design. These results cannot estimate real-world defect rates. All examples are now disclosed, so later runs measure regression.

## Reproduce the result offline

With the [Python dependencies](../requirements.txt) installed, run these commands at the repository root. They need no database, provider account or network connection.

```sh
.venv/bin/python -m assurance.contract_study verify
.venv/bin/python -m pytest -q tests/test_contract_study.py
```

Inspect the response example and export its two standalone OpenAPI documents. The export requires a new directory and leaves the archived examples untouched.

```sh
work=$(mktemp -d)
.venv/bin/python -m assurance.contract_study show 1465069a047d --out "$work/cold-chain"
.venv/bin/python -m assurance.signals contract "$work/cold-chain/before.json" "$work/cold-chain/after.json" --strict
```

The last command intentionally returns exit code **1**. Look for `enum[1]` and `maximum` in the finding. To compare a passing request, repeat the block with `17fe01aa7d64`. Expect exit code **0** and two permitted values checked.
