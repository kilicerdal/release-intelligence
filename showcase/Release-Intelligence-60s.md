# Release Intelligence in 60 seconds

[Archived recording](../docs/MEDIA.md#release-intelligence-60s) · [Read the engineering case study](../docs/CASE_STUDY.md)

This silent walkthrough uses captured screens from a running local build. The scripted payment scenarios are synthetic. Model choices are recorded. The replay and practice decision are executed during capture.

**0:00 · One recorded debit. $25 missing.**
A synthetic $25 payment starts at $1,000. After two timeouts, one debit is recorded and only $950 remains.

**0:05 · Would you release this change?**
Nine checks pass. Three reach the changed line. None verifies a retry after a lost confirmation.

**0:12 · The gap is one specific behavior.**
SET-104 asks whether a payment can be retried safely. Exercising the line alone cannot answer that.

**0:19 · What if the debit count is correct?**
A harder case loses two confirmations. The third request succeeds, but $25 is missing.

**0:26 · The smaller model picked the right test.**
Only Qwen 3B chose two lost responses. The rules and 27B chose a replay that missed the fault.

**0:34 · Remove the balance check.**
The other assertions pass, including the count of debits. The missing assertion leaves the result incomplete.

**0:42 · Restore the $975 assertion.**
The candidate fails. The repair passes. Reintroducing the fault makes the test fail again.

**0:52 · A reviewer holds the candidate.**
The receipt ties a human decision to the exact replay. No deployment takes place.
