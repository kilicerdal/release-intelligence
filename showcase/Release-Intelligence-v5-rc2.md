# Release Intelligence · The missing retry

[Archived recording](../docs/MEDIA.md#release-intelligence-v5-rc2) · [Try the exercise](../demo/interactive/index.html) · [Sample brief](Northstar-v5-rc2.pdf)

Silent walkthrough with on-screen captions. The payment is fictional. Rainline and the contract study are separate evaluations. PR #41 is a recorded public example from another repository.

## 00:00 · Northstar   /   Simulated PR #184

**Nine checks passed. Would you ship?** A new retry changes how the bank identifies a payment.

## 00:06 · Requirement   /   SET-104

**Three checks reached the change.** None tried a second request after the debit posted and the reply went missing.

## 00:12 · Payment replay   /   Request 01

**The bank debits $25. The reply times out.** Every build leaves $975 in the account. The customer still needs confirmation.

## 00:18 · Payment replay   /   Request 02

**All three say success. One took $50.** The candidate gives the retry a new key. That lets it debit the same payment twice.

## 00:24 · Boundary test   /   $500.01

**A correct balance can hide a failure.** The partial repair checks funds too early. It rejects a payment that already posted.

## 00:30 · Developer   /   Full repair

**Recognize the debit first.** Only a new posting needs a funds check. A retry should confirm the original payment.

## 00:36 · QA engineer   /   Regression suite

**Two amounts reveal two different faults.** Check the balance, response, debit count and settlement state together.

## 00:42 · Release signals   /   Six synthetic revisions

**The score drops from 85 to 70.** Inspect the remaining failures and contract changes. The score sets review priority.

## 00:48 · Mutation testing   /   Baseline

**Five faults survive two probes.** A passing result only helps when the test can detect the fault.

## 00:54 · Mutation testing   /   Expanded suite

**Seven probes expose all six faults.** Each selected failure has a healthy control. These results cover the seeded variants.

## 01:00 · AI trials   /   Rainline

**Can AI pick a useful test?** One local model scored 7 of 8. The other broke the required response format.

## 01:06 · AI trials   /   Follow-up responses

**Three assistants got all eight right.** Each answered once. This small exercise cannot rank providers or compare costs.

## 01:12 · Contract regression   /   OpenAPI 3.1

**102 breaks. Zero false alarms.** Checking each allowed value cleared all 84 false alarms on the same 186 cases.

## 01:18 · Public evidence   /   GitHub PR #41

**Two green jobs. What did they test?** The public run matches the branch and head. Job results alone cannot prove coverage.

## 01:24 · Executive brief   /   Erdal Kilic

**Hold the release. Ask for both checks.** Try the review yourself. Choose a role, challenge a repair and export your decision.

## Reproduce

Use the [local production build](../README.md#native-setup), Chromium and FFmpeg with libx264. Run `node scripts/flagship.cjs` from the project root. Set `RI_WEB_PORT` or `FFMPEG` to override the local port or binary. This regenerates the film, transcript, screenshots and sample PDF. The final decode checks 2,160 frames at 24 fps.
