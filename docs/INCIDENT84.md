# Reproduce a release handoff

Open the [portable incident room](../demo/interactive/index.html) in a browser, or visit `/incident` in the local application. All amounts and orders in this exercise are synthetic. The browser reads a recorded run. It cannot release code or move money.

## Check the decision

Choose **Block release**. Inspect **Warning** on the release timeline. At 5% of the 10,000 orders, order 240 had already received $10 too much. This is the first checkpoint with a divergence in the shadow replay. Holding the candidate keeps that defect off the simulated customer accounts.

Choose **Apply the repair**. Compare both receipts for order 240. Both builds posted $60 on the first request. Only the candidate posted the second $50. The independent oracle expects HTTP 200 followed by 409 and exactly one $60 posting.

Choose **Check customer balances**, then **Create handoff**. The report should distinguish the chosen outcome from the hypothetical alternative.

| Decision        | Orders exposed | Orders with excess credit | Excess before recovery | Correction entries |
| --------------- | -------------: | ------------------------: | ---------------------: | -----------------: |
| Approve release |         10,000 |                        10 |                   $100 |                 10 |
| Investigate     |              0 |                         0 |                     $0 |                  0 |
| Request a test  |              0 |                         0 |                     $0 |                  0 |
| Block release   |              0 |                         0 |                     $0 |                  0 |
| No decision     |     Unassigned |                Unassigned |             Unassigned |         Unassigned |

Switching the hypothetical rollout to **Pause at 5%** shows 500 orders, one affected order, $10 of excess credit and one correction. This comparison leaves the chosen decision untouched. A requested diagnostic records its original result separately from any later changes to the selected checks.

## Verify the files

- **Executive** explains the affected group and recovery risk. **Engineering** shows the responses and postings in order. **QA** gives a regression and the exact-limit control.
- **Preview handoff** contains the text saved by **Download report**. **Export evidence** includes the source replay and the selected review in JSON. Inspect `review.customerImpact` and `review.hypotheticalAlternative` separately. Monetary fields ending in `Cents` use integer cents.
- The decision persists between incident room tabs. **Start over** or a page reload clears it. Before any decision, both JSON outcomes are null.
- Compare the [recorded replay](../evaluation/v8.0/rollout.json) and [order trace](../evaluation/v8.4/rollout-metrics.json) with `./ri metrics`. The [browser tests](../e2e/incident-handoff.spec.ts) exercise both exports, keyboard navigation, an alternative rollout, leaving and returning to the scenario, and resetting the review.
