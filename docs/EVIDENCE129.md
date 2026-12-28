# Compare the evidence behind two reviews

**PAYMENT-482 · Saved decisions and PostgreSQL reports**

[Open review](http://127.0.0.1:3000/decision#review) · [Run locally](../README.md#try-it-locally) · [Decision format](RECEIPTS124.md) · [Database experiment](DB124.md) · [Python verifier](../scripts/check_review.py)

## Was the check omitted or did it fail?

1. Open **Open review** in the local dashboard and select **Open saved JSON**. Choose [omitted.json](../evaluation/v12.6/omitted.json).
2. Select **Compare another file** and choose [review.json](../evaluation/v12.4/review.json). The two examples use separate walkthrough settings against the same recorded Git merge and payment.
3. Read the highlighted rows. At 100% exposure, ten orders account for $100 in excess credits. At 5%, one order accounts for $10. These are different checkpoints in a recorded rollout. The smaller exposure does not establish that a repair worked.
4. The first reviewer compared separate orders and skipped the total check. The second selected the same order and found the failed check. The underlying trace still shows a $110 credit on a $100 payment. Both decisions block the candidate.
5. Select **Close comparison** to return to the first file. **Restore review** replaces the walkthrough settings. A fresh live replay is required before exporting again.

The comparison runs entirely in the browser. A failed replacement clears the old comparison. A mismatched second file leaves the verified first file available. Filenames do not determine the result.

## Did the database behavior change?

Open [postgres.json](../evaluation/v12.6/postgres.json) the same way. The saved selection is **One cent over** with **Portal first**. The candidate posted $100.01. The guarded version posted $40.01, declined the wallet request in full and left $59.99. Expand **Inspect all 12 saved trials** to see both writers and policies for every pair.

This sample comes from two local PostgreSQL sessions against disposable synthetic data. No database runs when you open the file. For a fresh comparison, run [Database trials](http://127.0.0.1:3000/decision#database), select a different schedule and choose **Save all trials**. Compare the two reports. Each file contains the full matrix and the schedule selected when saving. A changed selection can change the displayed amounts even when every corresponding trial agrees.

The checker reconstructs both writes in order. It requires the two opening balances, requested and posted credits, per-write balances, expected credits, final totals, remaining funds and a recorded lock wait in each trial. Changed amounts, reordered trials or a missing wait invalidate the file even if its checksum is recomputed. A verified report deliberately includes four overpayments in the original implementation.

Differences in second-update durations appear separately. These microseconds include client and scheduling overhead. A report records the observation of a wait. Opening a file cannot demonstrate that a database actually ran, authenticate the author or establish a performance regression.

## Check with the Python standard library

From the repository root, use the same command for either type. Replace the paths with your own downloads. Add `--json` for machine-readable results.

```sh
python3 -m scripts.check_review evaluation/v12.6/postgres.json
python3 -m scripts.check_review evaluation/v12.6/omitted.json \
  --compare evaluation/v12.4/review.json --json
```

| Exit | Meaning |
| --- | --- |
| 0 | All supplied files match the required evidence and version 2 checksum. Comparing different valid selections still returns 0. |
| 1 | A file is invalid or the pair mixes a decision and a database report. |
| 2 | At least one file is a verified earlier format. Unrecorded reviewer choices are unknown. |

The maximum size is 32 KiB per file. Each file uses UTF-8 JSON with distinct keys and integer amounts in cents. The version 2 checksum covers the canonical document without the checksum field, with sorted keys, compact separators and preserved array order. Decision exports use `ri-guided-review-2`. Trial exports use `ri-refund-race-2` and add the selected portal amount and first writer to the recorded matrix. The database endpoint retains its original `ri-refund-race-1` response. Both version 1 formats remain inspectable with limited evidence.

[Browser tests](../e2e/evidence129.spec.ts) · [CLI tests](../tests/test_evidence129.py) · [Trial checks in the browser](../app/decision/trial-report.ts)
