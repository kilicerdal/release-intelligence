# Evaluate Release Intelligence in five minutes

**The question for a hiring manager** is whether an engineer can spot a release that passes its tests and still gives a customer the wrong amount. This exercise uses synthetic payments. No accounts, API keys or live model calls are needed.

Start with the [running dashboard](http://127.0.0.1:3000/start) after [local setup](../README.md#try-it-locally). Setup time is separate. Press **Start timer** if useful. Choose one answer per step, read the feedback, then continue. The summary preserves your first choices. The guide sends no answers to a server. Reload or choose **Restart** for a clean run.

[![The first decision shows three green checks alongside two release choices.](../showcase/start-v84.png)](http://127.0.0.1:3000/start)

Without the dashboard, download the [offline incident room](../demo/interactive/index.html) as a raw file and open it locally. Choose **Investigate**, follow order 240 to the repair, then compare the rollout and recovery. The interactive scorecard belongs to the dashboard. Use the table below for a manual review.

| Time | Ask the engineer | Evidence to inspect |
| --- | --- | --- |
| 0–1 min | What is missing from the green build? | The first three [checks](../evaluation/v8.0/probes.json) never force the refund race. |
| 1–2 min | What did the customer receive? | Order 240 posted $60 and $50 on a $100 payment. Both requests succeeded. |
| 2–3 min | Could a blanket rejection pass the test? | Require the valid $60 + $40 split to post twice. Reject the second request at $40.01. Check both statuses and both credit lists. |
| 3–4 min | Does rollback fix posted credits? | Full exposure leaves $100 across ten orders. Ten corrections clear the excess. A second pass adds none. Blocking before exposure requires zero corrections. |
| 4–5 min | What can you defend about the repair? | It passed the specified 10,000 orders. Another schedule or deployment needs separate evidence. Ask for the [independent oracle](ORACLE.md). |

Give one point for each conclusion justified with a concrete observation. The score measures comprehension of this exercise. It is neither a validated hiring instrument nor a production safety score. The [browser checks](../e2e/welcome.spec.ts) exercise scoring, keyboard access, reset and narrow screens.

## Independent spot checks

With the [native environment](../README.md#native-setup) installed, run each command separately from the project root.

```sh
./ri analyze --base main --head candidate --enforce
./ri verify --repair PAYMENT-482
./ri analyze --base main --head repair --enforce
./ri metrics
```

The candidate reports BLOCK and exits 1. The repair reports zero differences and exits 0 in simulation. Compare the final output with the [recorded metrics](../evaluation/v8.4/rollout-metrics.json). The three-check suite missed all ten defective orders. The complete suite detected them. They represent one defect.

For an interview follow-up, open [the held-out study](BLIND84.md). Ask why calculating 881 cents cannot justify approving the observed 880 cents.
