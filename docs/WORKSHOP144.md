# Run a five-minute release review

[Take the five-minute challenge](https://kilicerdal.github.io/release-intelligence/#case-review) in your browser or choose it from a saved copy of the [offline tour](../demo/interactive/index.html). The [local dashboard](http://127.0.0.1:3000/challenge#case-review) offers the same five decisions. The examples use recorded synthetic evidence. Your answers have no effect on a release.

Start with the green Java build. Decide what the rebate tests establish, choose an assertion, advance the two refund transactions and check the model’s arithmetic. In the last chapter, write an optional reason for the release owner and decide whether the remaining evidence supports release. Use synthetic details only. The note can contain up to 400 characters.

## Pause and return

After your first decision, the workshop shows how it is keeping your progress. Try **Race the refunds** midway through the transaction replay. Return to **Five-minute review** to continue at the same event. The note, first answers, corrections and completed report all follow the same rules.

- When session storage works, the review survives reloads in the same tab. Dashboard run IDs and the offline tour have separate drafts. No answers or notes are sent to a service or written into links.
- If storage is blocked or a write fails, a message explains that only the open page can retain the review. You can still switch exercises and use Back and Forward on that page. Leaving or reloading can discard the draft. A browser may suppress its native exit warning.
- Choose **Reset challenge** or **Start a new review** to clear the current draft. Confirm **Clear answers and restart**, or press Escape to keep the review. Other runs stay intact. Browser session restoration can reopen tabs, so clear the draft explicitly on a shared device.

The challenge stores only practice state. It reconstructs scores and explanations from the cases. Invalid saved choices, out-of-range events and incompatible drafts start a fresh review. This is a self-assessment, with no verification of the participant or protection against editing browser storage.

## Find an exercise

On the dashboard, use **Workspaces** or press **Ctrl+K** or **⌘K** and search by name. A direct link keeps the current run. In the offline tour, use the workshop navigation or the **Explore** menu on narrow screens.

| Exercise           | Suggested dashboard search | Offline fragment  |
| ------------------ | -------------------------- | ----------------- |
| Five-minute review | engineering report         | `#case-review`    |
| Remove evidence    | remove evidence            | `#proof-lab`      |
| Parcel pricing     | parcel pricing             | `#parcel`         |
| Race the refunds   | deadlock                   | `#race`           |
| Fix an AI test     | fix an AI test             | `#model-test`     |
| Second opinion     | second opinion             | `#second-opinion` |
| Confidence study   | confidence study           | `#model-study`    |

For a system walkthrough, search **Architecture** or select **Trace the architecture** from the offline home page.

## Follow a decision to its evidence

After any answer, follow the evidence link below the explanation. The same link appears on the matching report row. **Back to my review** returns to the answer or the report in the open tab. The dashboard keeps the selected run. You can also append a fragment to the saved HTML file’s address or to `/challenge`. A shared fragment opens the evidence without your answers or note.

| Chapter     | Fragment              | What to inspect                                                                                                                                                                                         |
| ----------- | --------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Green build | `#evidence-build`     | Compare the original tests, the added assertion and the repaired code against the [three build records](../evaluation/v12.11/rebate.json).                                                              |
| Assertion   | `#evidence-assertion` | Compare the [two versions of the same JUnit method](../evaluation/v13.3/strength.json). The print-only method passes on the defect. That mutation experiment has no CLI verdict.                        |
| Concurrency | `#evidence-refund`    | Trace both entries in the [PostgreSQL journal](../evaluation/v14/race.json). Portal waited for Wallet but still spent against the original $100 balance.                                                |
| AI review   | `#evidence-bill`      | Compare the [recorded proposal](../evaluation/v12.2/template/review-replies.json) for a new 150-unit test with the three tariff bands. Separate the useful input from the incorrect $16.30 expectation. |
| Decision    | `#evidence-decision`  | Check which records support the hypothetical release. The separate refund lab demonstrates a database check. It cannot certify the imagined repair.                                                     |

### Why do two passing tests still block release?

1. Choose **Original tests**. Maven reports 2 of 2 passing at $1.04 and $1.06. The required $1.05 tie case is missing. `ri annotate --enforce` returns `BLOCK` with exit 1. **Hold** is the reviewer’s recommendation.
2. Choose **Add the assertion**. The same Java revision pays 10¢ where the rule requires 11¢. Now 2 of 3 tests pass. The CLI still returns `BLOCK` with exit 1, this time because the required test failed.
3. Choose **Repair the code**. All 3 tests pass. The CLI returns `MAPPED CHECKS PASSED` with exit 3. **Review** means the owner still needs to verify who produced this evidence and which build it covers.

## Keep the report

Choose **View my report** after the final decision. Retry any chapter to compare the first call with the revised answer. Each row gives the evidence reference, the reasoning behind the assessment and the next check.

- **Print or save as PDF** opens your browser’s print dialog. Each printed row includes its evidence fragment. The print view removes the workshop controls and uses dark text on white paper in either theme. Turn off browser headers and footers to omit the page address.
- **Save my report** downloads `release-intelligence-practice.json` with the scores, note, answers, assessments, explanations and next checks. Each `rows[i].evidence` contains an `offline` fragment, a `dashboard` path without a run ID and a `sources` array. Each source gives a repository file and JSON pointer, also shown under **Source records** in the evidence view. For example, `/runs/1` selects the second entry in the rebate build list. Keep a copy before clearing your draft.

[Browser checks for persistence and search](../e2e/continuity144.spec.ts) cover memory fallback, separate runs, malformed data and keyboard navigation. [Report checks](../e2e/workshop14.spec.ts) exercise correction, JSON export, print layout and confirmation in both editions. [Evidence checks](../e2e/continuity150.spec.ts) follow all five links from the answers and the report, then verify the downloaded references.
