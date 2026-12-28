# Race the refunds

[Replay the transactions](https://kilicerdal.github.io/release-intelligence/#race) · [Local dashboard](http://127.0.0.1:3000/challenge#race) · [Compare the original twelve trials](DB124.md) · [Recorded observations](../evaluation/v14/race.json) · [PostgreSQL harness](../assurance/field/race14.py)

Two channels each see enough money for a refund. Wallet wants $60 and Portal wants $50 against a single $100 payment. When does PostgreSQL have enough information to protect the customer?

## Try the blocked update

The browser replay and [offline tour](PORTABLE124.md) use saved observations. To run the experiment against PostgreSQL, open **Race the refunds** in the local dashboard. Choose **Wait and commit**, **Wallet · $60** and **At read**.

1. Advance three times with **Next step**. Wallet holds the row and sees $40 left. Portal waits for Wallet. The read-only observer still sees $100 and an empty journal.
2. Choose **Roll back instead**. Both the pending Wallet credit and its balance change disappear. Portal can post $50. The remaining balance is $50.
3. Select **Run in PostgreSQL** in the dashboard or **Compare recording** in the replay. Compare the predicted balance and journal with the independent observation. **Previous step** returns to the blocked update. Choose **Commit instead** to see how two successful writes can overpay by $10.
4. Select **At update**. Wallet commits $60. PostgreSQL checks the new balance and declines the second request in full. Reverse the first writer to see which channel gets paid.

The step controls move through a local prediction. No transaction stays open while you explore. Live runs create fresh synthetic data. The single-file tour reads the saved observation for the exact selection and makes no database or network calls.

## Four schedules, two orders, two policies

All amounts are integer cents in the code. **At read** makes the decision from the application’s earlier snapshot. **At update** checks affordability in the row update itself. Both writers use READ COMMITTED.

| Schedule | What the second writer sees | Final balance at read | Final balance at update |
| --- | --- | --- | --- |
| Wait and commit | Reads $100, waits for the row, then the first writer commits | −$10 | $40 |
| Roll back | Reads $100, waits for the row, then the first writer rolls back | $50 | $50 |
| Stale read | Reads $100 before the first commit and writes after it, with no lock wait | −$10 | $40 |
| One at a time | Reads the committed $40 before deciding | $40 | $40 |

The table assumes Wallet writes first. With Portal first, the guarded balance after its $50 credit is $50. If Portal rolls back, only Wallet posts and $40 remains. The stale-read example isolates the cause of the defect. The candidate can overpay even when no update ever waits.

A third read-only connection observes balances and journal entries together in a stable snapshot. In both waiting schedules the harness checks that PostgreSQL lists the first session as the second writer’s blocker before releasing the lock. After release the observer samples the first outcome before the second writer commits. The last observation includes every committed entry. A refused request has a zero credit. A rolled-back request has no entry.

## Deadlock and a complete retry

**Deadlock + retry** starts a separate experiment. Wallet and Portal each own an account containing $100. Wallet sends $60 to Portal while Portal sends $50 to Wallet. Each transaction posts a debit and a matching credit.

1. Each writer debits its own account and holds the row. Wallet tries to credit Portal. The harness observes the first wait before asking Portal to credit Wallet.
2. The observer checks both directions of the wait using `pg_blocking_pids`. PostgreSQL must abort exactly one transaction with SQLSTATE `40P01`. A timeout, missing wait or unrelated error fails the experiment.
3. After rollback, the survivor commits. The observer verifies both balances and the survivor’s two ledger entries. No debit from the aborted transfer may remain.
4. The victim retries once in a fresh transaction, including the original debit. Four entries must sum to zero. Each transfer must post exactly once and each account must equal its opening balance plus its ledger changes.

| PostgreSQL victim | After survivor commits, Wallet / Portal | After retry, Wallet / Portal |
| --- | ---: | ---: |
| Wallet | $150 / $50 | $90 / $110 |
| Portal | $40 / $160 | $90 / $110 |

Either victim is valid. The browser predicts both legal paths and checks the exact journal for the observed path. The real retry occurs inside the bounded database run. Stepping backward never repeats a transfer.

## Reproduce the observations

After [native setup](../README.md#native-setup), run these commands from the repository root using the project’s private PostgreSQL server.

```sh
sh db.sh
.venv/bin/python -m assurance.field.race14
.venv/bin/python -m pytest -q tests/test_race14.py
```

The first Python command checks the saved matrix and runs all 17 schedules afresh. Only the optional `--record` flag replaces [the offline observations](../evaluation/v14/race.json). After deliberately updating the recordings, rebuild the portable HTML with `node scripts/studio.cjs`. Stop a database you started for this exercise with `sh db.sh stop` when the dashboard is no longer using it.

The [browser model](../app/decision/race-plan.ts) reconstructs the selected schedule in TypeScript before displaying the observed column. Refund journal rows contain position, channel, request, opening read, credit and remaining balance. Transfer rows contain sender, account, attempt and signed change. [Browser tests](../e2e/race14.spec.ts) exercise the offline matrix, live rollback, live deadlock, missing journal legs, stale results and denied access.

The [API](../assurance/field/api.py) accepts only the named schedules at `POST /field/race`. A configured identity needs reviewer access to Northstar. The endpoint shares the two-slot replay limit and accepts no SQL, amounts, account IDs, connection settings or retry counts. Each run creates a private schema on the local socket or bundled Compose database and removes it on completion and handled failures. Abrupt database or process loss can interrupt cleanup.

These controlled schedules establish specific outcomes. They cannot estimate production deadlock rates, choose a preferred payee, prove throughput or authorize a release.
