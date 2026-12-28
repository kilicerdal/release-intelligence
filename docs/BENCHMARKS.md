# Benchmark lab

[Open the lab](http://127.0.0.1:3000/benchmarks) · [Download the recorded observations](../evaluation/benchmarks/report.json) · [Inspect the runner](../assurance/benchmarks.py)

Two questions guide the lab. Which payment defects survive familiar checks? How does the review queue behave as its history and reader count grow? The dashboard reads recorded data locally. Opening it never starts a database or sends data to a provider.

## Rebuild a mutation suite

Start in **Payment mutations**. Two $25 probes leave **five of six** seeded faults alive. **Phantom debit** shows a money movement the ledger count misses. Choose **Add this probe** and watch the survivor count fall. Switch to **Late reconciliation** and inspect the rejected retry. Select **All seven** to catch all six. Selecting probes recalculates coverage from recorded results. It does not rerun a provider in the browser.

The [runner](../assurance/benchmarks.py) uses a new account and the FastAPI test client for every cell. Each probe first runs against the [repaired provider](../bank/repaired.py). Its response sequence, balance, debit count, payment state and transfer identity must match the [independent contract](../assurance/lab/scenarios.py). An incomplete run or failed control stops collection. The baseline and expanded sets use identical assertions. Only the input cases change.

| Seeded fault | Baseline | A revealing probe | Observed failure |
| --- | --- | --- | --- |
| Attempt-specific key | Killed | $25, lose one confirmation | Two debits leave $950 rather than $975 |
| Late reconciliation | Survived | $500.01, lose one confirmation | The retry returns 409 after a committed debit |
| Exclusive limit | Survived | Spend exactly $1,000 | A valid payment is rejected |
| Phantom debit | Survived | $25, lose two confirmations | One debit is recorded but $50 leaves the account |
| Repeated callback | Survived | Replay a completed $25 transfer | The balance falls by another $25 |
| Minimum payment | Survived | Pay one cent | The smallest valid payment is rejected |

Each account starts with $1,000. The two baseline cases are ordinary settlement and a single lost confirmation followed by a retry. They form a deliberately small teaching suite, separate from the nine green checks on simulated PR #184 and the [property-based mutation gate](../assurance/lab/properties.py). All six changes are executable, selected examples. Their detection rate says nothing about faults outside that set.

[Java PIT](http://127.0.0.1:3000/benchmarks#java) displays the [archived Java report](../evaluation/v4/pit.xml). Open the two mutations at line 8, bytecode index 9. One forces true and one forces false. The operator is part of the mutation identity. The display maps each mutation to the [validator source](../examples/java/src/main/java/ri/LegacyReceipt.java) and the [JUnit method](../examples/java/src/test/java/ri/LegacyReceiptTest.java) that detected it. The XML identifies a method, without isolating an individual assertion. The full suite also runs [PIT afresh](../scripts/mutations.sh).

## Queue scaling

[Queue scaling](http://127.0.0.1:3000/benchmarks#scale) compares three history sizes and three reader counts. Change the metric, then select a bar to inspect both passes. **Download JSON** includes individual latencies and source fingerprints.

At 4,800 stored attempts, eight readers completed **398.29 pages per second**, 6.30 times the single-reader rate. Their p95 latency rose by 8.129 ms. At 240 attempts, four readers gave the highest observed throughput. Increasing to eight slowed the group. More concurrency helped some workloads and hurt others.

| Attempts | Readers | Pages/s | p50 ms | p95 ms | p99 ms |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 240 | 1 | 601.36 | 1.611 | 2.318 | 2.628 |
| 240 | 4 | 1,063.31 | 3.648 | 4.996 | 6.456 |
| 240 | 8 | 718.07 | 10.896 | 13.613 | 15.393 |
| 1,200 | 1 | 218.06 | 4.867 | 6.180 | 6.648 |
| 1,200 | 4 | 714.08 | 5.623 | 7.511 | 8.111 |
| 1,200 | 8 | 825.60 | 9.148 | 14.432 | 16.620 |
| 4,800 | 1 | 63.19 | 17.873 | 19.856 | 21.473 |
| 4,800 | 4 | 222.18 | 18.609 | 22.736 | 62.720 |
| 4,800 | 8 | 398.29 | 20.678 | 27.985 | 30.530 |

### How to interpret a point

- The run on 27 December 2026 UTC used local PostgreSQL 17.11, the [application schema](../schema.sql) and the same [queue function](../assurance/review_index.py) used by the dashboard. The fixtures add two attempts per review, split between two projects. Every third review carries a critical gap and every fifth has a hold.
- Each worker uses a separate autocommit connection. One untimed warm-up precedes a common start barrier. Each history uses a forward and reverse concurrency sweep in the order 1, 4, 8, 8, 4, 1.
- Each pass completes 96 page reads. A quarter each request the first page, second page, critical filter and pending Northstar reviews with project-scoped access. Each page has 12 cards. A separate Python calculation verifies totals, row ordering, scope, latest attempts, critical flags, validity and decision presence. A discrepancy aborts the run.
- The 1,728 measured reads exclude warm-ups. Per-read elapsed time includes Python queue execution, Java suite fingerprint lookup, SQL and result conversion. It excludes HTTP, connection setup and fixture generation. Throughput divides all 192 reads per point by combined wall time from barrier release to the last response of each pass. Individual readings are stored as integer microseconds in worker order. Percentiles take nearest ranks 96, 183 and 191 from the combined 192 sorted samples.
- The run measures a closed group of concurrent readers on one host. Cache state, thread scheduling and other activity affect timing. The two passes are short. The 62.720 ms p99 at four readers on the largest history warrants another run before drawing conclusions about tail latency. No production capacity, SLA or user limit follows from this experiment.

## Reproduce

Use the project's [native verification setup](VERIFY.md). The verification command checks source hashes, replays all seven healthy controls and 42 mutant probes, compares the PIT inventory and recalculates the summary from its raw samples. It makes no new timing claims. Hashes help detect changes within this package and cannot establish independent custody.

```sh
.venv/bin/python -m assurance.benchmarks verify
.venv/bin/python -m pytest tests/test_benchmarks.py -q
```

For a fresh timing run, use a non-root account with PostgreSQL server tools on the path. Each invocation creates a disposable Unix-socket-only cluster and removes it on exit. Use a new output filename each time. To repeat Java mutation testing, run the separate PIT helper.

```sh
.venv/bin/python -m assurance.benchmarks run --out .local/queue-run.json
.venv/bin/python -m assurance.benchmarks verify --report .local/queue-run.json
sh scripts/mutations.sh
```

The [browser tests](../e2e/benchmarks.spec.ts) check the interactive suite, Java mutation identity, chart values, downloaded report and compact layouts. For transaction timing, worker restarts and delayed delivery, see the separate [engineering lab](ENGINEERING.md).
