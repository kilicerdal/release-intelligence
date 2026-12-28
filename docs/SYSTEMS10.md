# One cent, four writers and two databases

A payment appears healthy if the HTTP responses look right, the migration completed and both account balances add up. Each of those signals can conceal a different defect. This lab tests the order of individual postings, who owns them, what changed in storage and whether a retry can safely repeat work after a lost reply.

[Results](../evaluation/v10/systems/report.json) · [Every schedule and counterexample](../evaluation/v10/systems/traces.json) · [Raw database and process observations](../evaluation/v10/systems/observations.json) · [Regression tests](../tests/test_systems.py)

## Reproduce the evidence

Run from the project root after [native setup](../README.md#native-setup). The first command runs the real threaded schedules, verifies the posting controls and recomputes migration verdicts from the stored observations. The second includes property tests. Neither command opens a database or network connection.

```sh
.venv/bin/python -m assurance.systems verify
.venv/bin/python -m pytest tests/test_systems.py -q
```

For fresh database evidence, run the next command as an ordinary user with PostgreSQL tools on the path. It needs permission to start local processes, create Unix sockets and bind ephemeral loopback ports. No dashboard, running database, hosted service or model is required.

```sh
TMPDIR=/tmp .venv/bin/python -m assurance.systems live
```

The [runner](../assurance/systems/observations.py) creates a private PostgreSQL cluster with TCP disabled, three disposable databases and synthetic data. It refuses PostgreSQL connection overrides that could interfere with isolation. It ignores the dashboard DSN. On exit it stops the private cluster and removes its temporary directory. A fresh run must match the saved raw observations, their derived report and all recorded histories. The separate `record` command intentionally replaces those three files for a new experiment.

## v8.6 · Which histories are legal?

The earlier [10,000-order replay](ORACLE.md) fixes one write order. The new [scheduler](../assurance/systems/schedules.py) starts one thread per request and waits until every thread has read the same principal. A sequence of signals controls the order in which the threads enter the write boundary. All requests overlap, so every serial permutation is a possible explanation of a correct run.

The independent contract computes each legal sequence from the approved prefix. The candidate accepts against the initial read. The repair rechecks the remaining principal under a lock. The comparison includes responses by request ID and the complete ordered posting list. It accepts a result if at least one legal serial history explains both.

| Requests against $100 | Write orders | Distinct legal histories | Illegal candidate histories | Illegal repaired histories |
| --- | ---: | ---: | ---: | ---: |
| $60, $50 | 2 | 2 | 2 | 0 |
| $60, $50, $10 | 6 | 4 | 6 | 0 |
| $30, $30, $30, $10.01 | 24 | 24 | 24 | 0 |
| $25, $25, $25, $25 | 24 | 24 | 0 | 0 |
| **Total** | **56** | **54** | **32** | **0** |

Every order runs twice on each build from fresh state. That gives 224 primary executions. The repeated runs, minimization attempts and multiple symptoms of one stale-read defect do not add new defects to the count. Several serial orders can have the same observed outcome because declined calls leave no posting.

Try these commands individually. Amounts are integer cents and the arguments identify A, B, C and D in input order.

```sh
.venv/bin/python -m assurance.systems schedule 6000 5000 --order AB
.venv/bin/python -m assurance.systems schedule 6000 5000 --order BA
.venv/bin/python -m assurance.systems schedule 6000 5000 1000 --order CBA
.venv/bin/python -m assurance.systems schedule 3000 3000 3000 1001 --order DCBA
```

The first two repaired runs admit opposite winners. In the third run, removing C leaves B then A and preserves the failure. The last run requires all four requests to exceed the cap. For every invalid candidate history the minimizer tries order-preserving subsequences by increasing length and keeps the first reproducing witness. The guarantee covers those subsequences and the specified schedule. It does not cover arbitrary real-time interleavings.

## v8.7 · Can two equal credits belong to the wrong requests?

A $50 payment accepts two $25 refunds. The first reply is lost. Delivery repeats under the same request ID. The [book](../assurance/systems/identity.py) returns the original receipt with the same posting ID. A reversal of the first request restores $25 once. Repeating that reversal returns the original result. A different reversal ID for the same request is declined.

| Posting ID | Owner | Effect on credited amount |
| --- | --- | ---: |
| entry-1 | r-1 | +$25 |
| entry-2 | r-2 | +$25 |
| entry-3 | undo-1 | −$25 |

Seven valid deliveries yield four original receipts and three postings. An independent audit replays deliveries from the set of still-active credits, checks the receipt-to-posting relationship and compares every signed amount. Switching the two original owners preserves the monetary total and fails the audit. The other controls remove a posting, duplicate it, reuse an ID, change the reversal amount or reuse a request ID with a new amount. The tests also check that replaying an earlier decline after a reversal cannot turn that same request into a new credit.

## v9.5 · What did a successful migration change?

The [migration harness](../assurance/systems/migrations.py) starts each case with four stored payment rows, including fractional amounts, two currencies and a nullable payment note. It captures each column's type, required flag and default from the PostgreSQL catalog. A transaction that always rolls back probes the currency assigned to a fresh insert. An ID-by-ID comparison checks the existing payment values in integer cents.

All five forward migrations committed successfully. The verdict is based on schema, payment values, actual insert behavior and recovery.

| Migration | Existing rows altered | Inverse operation alone restored everything | Verdict |
| --- | ---: | --- | --- |
| Add a nullable reference | 0 | Yes | Pass |
| Round amounts to whole units | 3 | No | Block |
| Default new payments to EUR | 0 | Yes | Block |
| Move one cent between two USD payments | 2 | Yes | Block |
| Remove payment notes | 3 | No | Block |

The reallocation changed $100.20 to $100.19 and $25.49 to $25.50. The USD total was unchanged. Restoring the old column type after rounding cannot recreate the missing cents. Restoring the note column cannot recreate its original text. Those two cases needed the pre-migration copy of the actual rows. The final schema and records matched the original state in all five drills.

The [raw observations](../evaluation/v10/systems/observations.json) record the original, upgraded, reversed and final states. The audit covers the payment table and these five explicit migrations. It does not infer application compatibility, index performance or safe production rollout from a successful rehearsal.

## v9.6 · When did the network fail?

A debit worker stores a $25 debit and an outbox event in one transaction. A relay sends the event over a TCP connection on the loopback interface. A receiver commits a receipt and an account credit to a separate PostgreSQL database. Only a complete matching acknowledgment allows the relay to mark the event delivered.

```mermaid
sequenceDiagram
    participant D as Debit worker
    participant A as Debit database
    participant R as Relay
    participant C as Credit worker
    participant B as Credit database
    D->>A: Debit 2500 and persist event
    R->>A: Read pending event
    R->>C: Send identified transfer over loopback
    C->>B: Commit receipt and credit together
    C--xR: Acknowledgment interrupted
    R->>A: Restart and read the same event
    R->>C: Repeat delivery
    C->>B: Confirm existing receipt and amount
    C-->>R: Complete acknowledgment
    R->>A: Mark delivered
```

The [process harness](../assurance/systems/services.py) terminates workers at controlled transaction boundaries and separately ends TCP frames halfway through transmission. Each case has its own transfer ID and initial sender balance of $100. The observer reads both databases after the interruption and again after recovery.

| Interruption | Debit count | Credit count | Pending deliveries |
| --- | ---: | ---: | ---: |
| Debit process exits before commit | 0 | 0 | 0 |
| Debit process exits after commit | 1 | 0 | 1 |
| Truncated request | 1 | 0 | 1 |
| Credit process exits before commit | 1 | 0 | 1 |
| Credit process exits after commit | 1 | 1 | 1 |
| Truncated acknowledgment | 1 | 1 | 1 |
| Relay exits before checkpoint commit | 1 | 1 | 1 |
| Relay exits after checkpoint commit | 1 | 1 | 0 |

Each recovery resubmits the same request and replays any pending event in fresh processes. Every case ends with one debit, one credit, $75 on the sender, $25 on the receiver and no pending delivery. A deliberate duplicate delivery leaves those values unchanged. Reusing the same event ID with a one-cent difference fails.

These observations establish convergence after explicit retry under eight controlled faults. They use two databases on one private PostgreSQL cluster, local processes and real loopback sockets. They do not measure cross-host partitions, independent database outages or recovery latency under load.
