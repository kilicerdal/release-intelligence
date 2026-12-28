# Release Intelligence · One payment, two refunds

[Watch the 88-second silent walkthrough](Release-Intelligence-v10.mp4) · [Read the v10 study](../docs/V10.md) · [Open the local investigation](http://127.0.0.1:3000/investigate)

**Erdal Kilic · v10 investigation workspace**

This film follows a synthetic refund through a live local comparison, recorded engineering studies and a browser-only import. The captions and actions below provide a printable alternative. Timestamps mark the start of each scene.

## 00:00 · Live comparison

**One payment. Two refunds.** A customer paid $100. Two requests arrive for $60 and $50. Which credits should the system accept?

Run refund case 0 and pause on Inputs.

## 00:08 · Candidate

**The extra $10** The candidate checks each request against the original payment. Both pass, and the customer gets $110 back.

Select Candidate. The expected list contains only $60.

## 00:16 · Repair

**Check what remains.** The first credit leaves $40. The repair rejects the $50 request. Compare the actual credits with the expected list.

Select Repair. Both lists now show a single $60 credit.

## 00:24 · Git history

**Both branches passed.** The wallet and portal each pass their own checks. In the test repository, merging them pays out $110 against a $100 limit.

Open Git history with both channels enabled. The combined $110 blocks the release.

## 00:32 · Rollout order

**Install the limit first.** The guard checks the shared balance before either channel can overpay. In this order, every rollout step stays within budget.

Enable the shared refund limit and place the guard first. Each step uses a fresh order.

## 00:40 · Test quality

**12 rows. Only 9 tests.** One worker sent its results twice. Another worker’s tests are missing. Counting distinct test IDs exposes the gap.

Select Duplicate delivery. The inventory flags the missing catalog and repeated loans results.

## 00:48 · Recovery

**Whose cent is it?** A migration moves one cent between customers. The total still balances. Comparing each record catches two changed rows.

Select Move one cent between customers in the recorded PostgreSQL rehearsal.

## 00:56 · AI review

**Eight approvals slipped through.** Across 288 recorded local replies, a guard caught 44 of 52 unsafe approvals. The same receipts appeared under several conditions.

Open the paired study and choose receipt T46033.

## 01:04 · Receipt T46033

**159 cents should be 160.** Qwen3.5 27B repeated the observed amount. Both the model and the guard approved a payment that was one cent short.

Read the full evidence result for T46033. The target is HOLD. The model and guard both say PASS.

## 01:12 · Local import

**Late on the due date?** The library example marks a book late on the day it’s due. Import the local results and map the loan tests to catch the error.

Load the local JSON file, map Loan.java to LOAN-14 and include every reported check.

## 01:20 · Handoff

**Keep the evidence.** The repaired revision passes the mapped tests. Export the report and replay the checks before trusting the imported results.

Select the repaired revision, repeat the mapping and download the HTML report. The import does not verify who ran the tests.
