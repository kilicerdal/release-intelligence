# Ledger lab

Why did a $960 purchase fail when the statement showed $975? In this synthetic Northstar Bank case, the statement and the customer's complaint are both accurate.

Open `/ledger#incident` in the running app. Move through the balance events, compare the three deployments and check your finding. The exercise resets locally. The same evidence is available from **Download JSON** and [the recorded report](../evaluation/ledger/report.json).

This is a separate payment simulation. It uses fictional IDs and amounts, real local PostgreSQL transactions and deterministic examples. It needs no external account, model or paid API.

## Reproduce the evidence

From the project root with the [project dependencies](../README.md) installed, replay the recorded observations offline.

```sh
.venv/bin/python -m assurance.ledger verify
.venv/bin/python -m pytest tests/test_ledger.py -q
```

To repeat the process races, crashes and rollback checks, use the project’s private PostgreSQL instance.

```sh
sh db.sh
.venv/bin/python -m assurance.ledger run
.venv/bin/python -m pytest tests/test_ledger_postgres.py -q
```

If you started the instance just for these checks, `sh db.sh stop` shuts it down. The lab uses the socket selected by [the project connector](../analysis_engine.py). An explicit `RI_DATABASE_URL` must specify a single local Unix socket directory, database and user. The role needs permission to create a schema. Each run creates a unique schema and drops it on exit. Network database targets are rejected.

| Command  | What it establishes                                                                                                                                                                        |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `verify` | Checks the source and fixture fingerprint, tests the recorded database observations against explicit controls, and recomputes the deterministic examples. It never connects to PostgreSQL. |
| `run`    | Launches fresh worker processes and checks that the live observations and recomputed examples match the recorded report. It leaves the report untouched.                                   |
| `record` | Repeats the live drills and writes a new report after their controls pass. Use this only when deliberately updating the evidence and review the changes.                                   |

The app renders a local snapshot. Changing a switch selects a recorded outcome and never writes to a bank or database. The [browser scenarios](../e2e/ledger.spec.ts) exercise keyboard navigation, narrow views, incident attribution, report download and the release controls.

## What each view tests

| Route                | Question                                            | Evidence                                                                                                                  |
| -------------------- | --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `/ledger#incident`   | Could a correct closing balance hide customer harm? | A six-event reconstruction compares the observed payment with a stable-key control.                                       |
| `/ledger#durability` | Do retries or a worker crash produce another debit? | Independent processes, observed database lock waits, abrupt exits on either side of commit and fresh reads.               |
| `/ledger#reconcile`  | Can counts and currency totals hide omissions?      | A statement includes a duplicate of one payment and omits another for the same amount.                                    |
| `/ledger#calendar`   | Which business day owns a payment?                  | Fourteen fixed instants cover the cutoff, local midnight, weekends, sample closures and both daylight-saving transitions. |
| `/ledger#currency`   | Can a receipt drift from the original quote?        | Eight cases compare exact decimal results with sample receipts for USD, JPY and KWD.                                      |
| `/ledger#rollout`    | Can two passing changes cause a failure together?   | Four build compositions, four flag combinations, four service routes and three receipt formats.                           |

## Transaction boundaries

The [schema](../assurance/ledger/schema.sql) keeps the opening and available balances, a durable debit receipt keyed by account and token, and a separate journal for format migrations. Amounts in the database are integer minor units. The [payment adapter](../assurance/ledger/postgres.py) locks the wallet, checks the request against an existing receipt and checks funds only for a new debit. Balance and receipt commit together. A separate test forces a receipt constraint failure after the balance update and verifies that both writes roll back.

The parent holds the wallet row until four distinct application processes and PostgreSQL backend sessions have all reached a lock wait. It then releases the row. With a stable transfer ID, one worker posts and three replay the result. With a new key for each attempt, all four post. The report omits machine-specific process IDs, wall-clock timings and nondeterministic winner order.

| Worker exit            | First independent read | Retry             | Final state        |
| ---------------------- | ---------------------- | ----------------- | ------------------ |
| Before commit, exit 72 | $1,000 and zero debits | Posts once        | $975 and one debit |
| After commit, exit 73  | $975 and one debit     | Finds the receipt | $975 and one debit |

Each worker exits abruptly before acknowledging the request. PostgreSQL remains running. This measures recovery from an application process exit. Server crashes, disk faults and power loss are outside this drill.

## Release and settlement controls

- **Builds and flags.** [PR 201 and PR 202](../assurance/ledger/rollout.py) are simulated changes. One enables a resend on timeout. The other changes the debit key on each attempt. Under a lost reply, only the combined build with both flags enabled double-debits. A clean reply hides that interaction. Reusing the original transfer ID resolves it in the model.
- **Mixed versions.** Both worker processes connect before the first delivery. After dropping the first reply, the client routes the retry to the second worker. Only the v1 to v1 route preserves one debit. Both cross-version directions and v2 to v2 expose duplicate postings.
- **Rollback.** A writer persists legacy, nested and dual-format receipts in PostgreSQL. A fresh session reloads the JSON. The v2 reader recovers the original amount from all three. The v1 reader requires the original cents field. The nested-only write therefore blocks rollback. Conflicting dual values fail the v2 read.
- **Reconciliation.** The [ledger extract](../evaluation/ledger/book.csv) and [statement](../evaluation/ledger/statement.csv) are separate synthetic inputs. The [matcher](../assurance/ledger/finance.py) compares row multiplicity by settlement day, transfer, currency and amount. Reordering passes. The duplicate P17 and missing P18 remain visible even though both sides have four rows and identical totals in each currency.
- **Settlement dates.** The sample policy closes at 17:00 in New York. An instant exactly at cutoff rolls forward to the next open weekday. The calendar skips three explicit sample holidays. A fixed 22:00 UTC control misclassifies four cases during daylight time. The fixtures illustrate one fictional calendar.
- **Currency.** The converter rejects excess source precision, uses an exact decimal quote and rounds once at the destination scale using ties to even. It checks one quote-drift example against a supplied receipt. This exercise uses fixed rates and does not request live exchange data.

<details>
<summary>Incident answer and attribution limits</summary>

[The reconstruction](../assurance/ledger/incident.py) locates the first divergent posting at 09:05:12 New York time. R732 had just introduced attempt-specific keys on top of R731’s automatic retry. The same payment posted twice. The available balance reached $950 instead of $975, so the $960 authorization failed. R733 changed the receipt layout after the duplicate debit and before the customer saw the decline.

The reversal restored the correct balance six minutes after the duplicate. The authorization is a decision probe, with no additional card settlement on either path. The build comparison reproduces the interaction, providing evidence beyond timing alone. This attribution is limited to the controlled scenario.

</details>
