# Two successful refunds, one incorrect release

**An independent SDET case study by Erdal Kilic.** Northstar, its customers and the release sequence are fictional. The executable controls and the observed local test results are available for inspection.

[Exercise](../demo/interactive/index.html) · [Reproduction](FORENSICS.md) · [Rollout evidence](../evaluation/v8.0/rollout.json) · [Design review](TECHNICAL_REVIEW.md)

## The decision

A $100 payment has two pending refund requests for $60 and $50. Both workers check the limit before either writes. Each sees $100. Both approve. A customer receives $110. No valid order of sequential operations permits both successes.

The team deciding whether to release sees three passing checks. Each amount works in isolation. Sequential calls respect the cap. The expected number of receipts arrives. Together these observations say nothing about what happens when both decisions use one snapshot.

[![The approval path shows two successful requests and a ten-dollar excess.](../showcase/refund-v80.png)](../assurance/forensics/payments.py)

## The minimum proof

| Order | First writer | Second writer | Final credits |
| --- | --- | --- | ---: |
| A then B | A receives 200 | B receives 409 | $60 |
| B then A | B receives 200 | A receives 409 | $50 |
| Faulty overlap | A receives 200 | B receives 200 | $110 |
| Positive control | A receives 200 | B requests exactly $40 and receives 200 | $100 |

A probe that expects exactly $60 would reject the legal B-first history. A probe that checks only the upper bound would accept zero postings. The [threaded experiment](../assurance/forensics/payments.py) evaluates possible orders. The [regression](../tests/test_refund_1.py) pins a specific order, then checks status, posted amounts and the cap.

## What the repair must guarantee

| Option | Strength | Remaining question |
| --- | --- | --- |
| Deduplicate on request ID | Handles delivery of the same refund twice | A and B have different IDs. How is remaining principal allocated? |
| Recheck under a lock | Makes the demonstrated read and update indivisible | An in-process lock cannot coordinate every service instance. |
| Conditional database update within a transaction | Can coordinate writers sharing a database | A production design must also couple the update, receipt, idempotency and ledger entries, and test crash boundaries. |

This exercise implements the second option for the controlled in-memory race. The [earlier PostgreSQL drill](LEDGER.md) independently exercises retry durability. Those results do not establish a deployed financial transaction protocol.

## Why the canary matters

The [paired comparison](../assurance/rollout/__init__.py) replays a deterministic schedule without starting a thread for each order. This keeps the rare cohort identical between builds and makes a small failure population easy to inspect. It cannot estimate how often a real scheduler would create that overlap.

[![The full release matches the reference on 99.9 percent of orders. Every concurrent order differs.](../showcase/rollout-v80.png)](../evaluation/v8.0/rollout.json)

| Traffic examined | Concurrent orders | Excess credit if released | Decision |
| --- | ---: | ---: | --- |
| 1% | 0 | $0 | Keep observing. The affected group has no exposure. |
| 5% | 1 | $10 | Pause. Order 240 diverges. |
| 100% | 10 | $100 | Reconcile all ten orders. |

The last two rows are alternative simulations. A real rollout would stop at the pause. Comparison uses proposed outcomes in isolated state. There is no live mirroring of writes. The exercise records corrective entries without initiating any financial action.

## What I would show in an interview

1. Reproduce both write orders, including the valid exact-limit control.
2. Remove the concurrency and cap assertions. Compare the measured full and selected suites using `./ri shadow`.
3. Show how a model can cite the correct data while approving an incorrect result in the [one-cent experiment](ADVICE.md).
4. Finish with the generated regression and review the [five findings](TECHNICAL_REVIEW.md). These include a defect in the first version of the regression generator itself.

The most useful question for an engineering review is which observation would convince us that this repair is wrong. A successful status paired with an absent credit is one concrete answer.
