# Engineering lab

A sold-out show has one seat left. Jo’s hold on A12 expires at five minutes. Kai immediately reserves the seat. At 5:12 a delayed message tells the system to release Jo’s hold. At 5:15 Kai tries to confirm.

The first defect appears **three seconds before checkout fails**. A test that checks only whether the expiry handler returned successfully misses the lost reservation.

## Inspect the failure

1. Open [Reservations](http://127.0.0.1:3000/engineering#theatre). Select **First mismatch at 5:12**. The candidate releases A12. Kai’s confirmation then finds no matching hold.
2. Select **Owner check** without changing the step. Kai now keeps the seat. Switch the scenario to **BOX-02 · Same customer**. Jo’s second hold disappears because the old and new holds belong to the same person.
3. Select **Hold ID check**. The repair checks the customer, hold ID and time. Try **BOX-03 · Early expiry** to inspect the five-minute boundary.
4. Open [Fault drills](http://127.0.0.1:3000/engineering#drills) to compare the state before and after each interruption. In [Performance](http://127.0.0.1:3000/engineering#performance), select **Compare +10 ms delay** to test the detector.

The page reads one [recorded local run](../evaluation/engineering/report.json). **Download JSON** includes the command traces, database observations and all raw timings. No browser action starts a worker, restarts a database or requires a model.

## What the cases establish

[The cases](../examples/theatre/cases.py) specify responses and final state independently of the [transition function](../examples/theatre/reservations.py). Each build runs the same commands. A pass requires every response and the final seat to match. The candidate passes 6 of 9 cases, the owner check passes 7 and the repaired build passes all 9.

| Case | Required behavior | Failing build |
| --- | --- | --- |
| BOX-01 | A delayed expiry preserves a different customer’s new hold. | Candidate |
| BOX-02 | A delayed expiry preserves a new hold for the same customer. | Candidate and owner check |
| BOX-03 | A matching expiry at 299 seconds is too early. | Candidate and owner check |
| BOX-04 | A confirmation at 300 seconds is too late. | None |
| BOX-05 | A second buyer cannot reserve or confirm an active hold. | None |
| BOX-06 | A lost confirmation can be retried after the deadline. | None |
| BOX-07 | Repeated expiry releases the original seat once. | None |
| BOX-08 | An old checkout cannot claim a newer hold. A sale closes the seat. | None |
| BOX-09 | Retrying an active reservation preserves its deadline. | None |

Juniper Theatre and its customers are fictional. The command model uses elapsed seconds, distinct IDs for new holds and a single performance. It omits refunds, multi-seat purchases, customer authentication and a physical ticket printer. These are separate controls from the payments study and do not change its results.

## Exercise the database

[The adapter](../assurance/engineering/drills.py) locks one inventory row, runs the repaired transition and writes each changed state and its event in the same transaction. A ticket has a unique seat key. The display applies an event only if its revision exceeds the last revision for that seat.

| Trial | Failure injected | Evidence required to pass |
| --- | --- | --- |
| Database restart | Fast PostgreSQL restart after writing a ticket but before commit | The connection breaks. The committed hold survives unchanged. A retry creates one ticket and two events overall. |
| Worker exit | The worker exits with code 73 after commit and before acknowledgement | The original ticket is durable. Replaying the confirmation returns that ticket with identical stored state. |
| Eight buyers | Eight connections leave a barrier together and request one seat | Exactly one hold wins. The other seven requests are rejected. Only the winner confirms. |
| Delayed delivery | The display receives revisions 3, 1, 3 and 2 with a 20 ms pause between deliveries | Only the first update changes the display. The sold seat never reopens. |

A controlled restart tests rollback. A worker exit tests a lost acknowledgement. Neither demonstrates recovery from disk loss, a regional outage or a multi-node failover. The identity of the winning customer can change across runs.

## Reproduce the run

From the repository root, use the project’s Python environment and local PostgreSQL server tools with `initdb` and `pg_ctl` on `PATH`. Run as a non-root user. See [verification setup](VERIFY.md).

```sh
.venv/bin/python -m pytest -q tests/test_engineering.py
sh scripts/engineering.sh --verify .local/engineering/first.json
sh scripts/engineering.sh --verify .local/engineering/next.json --compare .local/engineering/first.json
```

The CLI clears PostgreSQL connection overrides and starts a [private temporary cluster](../assurance/lab/durable.py) with a Unix socket and no TCP listener. It checks the socket and server data directory before restarting. The fixture stops the cluster and removes its temporary directory on exit. The demo database stays separate. Choose distinct output paths to retain local history. The CLI refuses to overwrite the recorded report.

## Read the measurements

The [timing code](../assurance/engineering/timing.py) opens four connections and warms each one up before a shared start. Each connection then issues 40 requests. A run always includes 160 completed attempts.

| Workload | New holds | Other completed requests |
| --- | ---: | --- |
| Opening night | 160 | None |
| Competing requests | 40 | 120 rejected buyers |
| Duplicate requests | 40 | 120 retries of existing holds |

Each workload runs three times in order. A baseline and a repeat establish the local comparison. A positive control deliberately adds 10 ms of requested wait per attempt. The nine runs produce **1,440 timed attempts**. Actual waits depend on scheduling.

Latency starts before any injected wait and ends after transaction commit. It includes row-lock waits and excludes connection setup, warm-up and HTTP transport. Samples are integer microseconds. The nearest-rank p50, p95 and p99 are the 80th, 152nd and 159th sorted observations. Throughput divides completed attempts, including rejections and retries, by wall time from barrier release to the last completion. Higher throughput can reflect fewer writes per request.

A slowdown requires all three conditions together.

- Throughput falls at least 30%.
- p95 rises at least 25%.
- p95 also rises at least 1.5 ms.

Every injected slowdown must register for verification to pass. An ordinary slowdown produces an alert. Add `--strict` to fail after saving the report if an ordinary slowdown appears. With `--compare`, the CLI also checks the earlier protocol and timing arithmetic, then compares each current repeat to the corresponding previous repeat.

If a fresh run fails, the requested output retains the observations available before failure and a `validation` marker with `status: failed` and a fixed failure category. Incomplete runs may have only partial observations. These diagnostic files are rejected by the passing-report validator. The CLI still exits unsuccessfully; a missed injected control or strict timing alert is not converted to a pass. Raw timings, drill observations and exception details stay local. Hosted failure diagnostics expose only an allowlisted category. The published reference report remains unchanged.

Compare runs on the same machine with similar background load and database settings. A single pair of short trials cannot determine production capacity or statistical significance. A noisy run warrants another measurement and investigation.
