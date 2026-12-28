# Two identical downloads hid different decisions

A reviewer opened Repair directly. Another added the total credits assertion and saw it fail. The dashboard showed different outcomes, yet the original JSON downloads were identical. The evidence explained what the candidate did. It could not tell us which checks the reviewer had selected.

[Inspect a saved example](../evaluation/v12.4/review.json) · [Open a review](http://127.0.0.1:3000/decision#review) · [Read the verifier](../scripts/check_review.py) · [Browser regression tests](../e2e/review124.spec.ts)

## Recreate the distinction

1. [Start the dashboard](../README.md#try-it-locally). Select **Repair**, **Run three controls**, then **Download decision**. Keep the file.
2. Select **Reset demo**. On **Assertion**, select **Add total credits check**. Return to **Repair**, run the controls and download a second file.
3. Choose **Open review**. Try each file. Both block the candidate. One records an omitted check, the other a failed check.
4. Choose **Restore review**. Check the order comparison, the total credits toggle and the exposure level. Stored results are historical. Export becomes available again after a new replay.

The [sample](../evaluation/v12.4/review.json) uses the same order, 5% exposure and the total check. It exercises the importer without a first export.

## Check a download outside the app

From the project root, run the following with Python 3.13. Replace the example path with your file to check a different review. The checker uses only the standard library and the local evidence.

```sh
python3 -m scripts.check_review evaluation/v12.4/review.json
python3 -m scripts.check_review evaluation/v12.4/review.json --json
```

| Exit | Meaning |
| --- | --- |
| 0 | The version 2 file matches the recorded case, the reviewer selections and all checksums. |
| 1 | Unknown format, invalid file, inconsistent evidence or altered checksum. |
| 2 | The version 1 evidence matches. The previous format did not store reviewer choices. The browser allows inspection only. |

A verified receipt can contain a **blocked** decision. The command verifies what the record says. It cannot approve a release.

## What the record contains

The `ri-guided-review-2` format keeps the original Git branches, order trace, recorded exposure checkpoint and three fresh Python control results. Its `review` section records the comparison, exposure percentage, each check's selection and outcome, and the replay engine.

| Selection | Total credits | Review outcome | Candidate |
| --- | --- | --- | --- |
| Three original checks | OMITTED | INCOMPLETE | BLOCK |
| Original checks and the total | FAIL | FAIL | BLOCK |

The comparison setting lets a reviewer examine same-order versus separate-order behavior. The stored incident always records the original merged defect. The [two-session database experiment](DB124.md) has its own results and separate export.

Both implementations reject duplicate fields, unsupported shapes, altered checks and out-of-order postings. Each accepts at most 32 KiB of UTF-8 JSON. The independent Python command reconstructs all three expected postings without calling the server.

The file checksum covers all fields except itself using SHA-256 over compact JSON with sorted object keys, integer cents and preserved array order. The three underlying payment receipts keep their existing server fingerprints. Checksums detect inconsistencies. A person who rewrites a file can also generate new checksums. The record supplies no proof of authorship or identity.
