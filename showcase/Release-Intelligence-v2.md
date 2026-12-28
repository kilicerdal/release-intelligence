# Release Intelligence walkthrough

[Archived recording](../docs/MEDIA.md#release-intelligence-v2)

Times are approximate. The recording uses a local production build with an isolated database.

**0:04 · The Gap**
All nine checks passed. Three reached the changed line, yet none retried a payment after its confirmation was lost.

**0:11 · Reproduce**
A separate test commits a $25 debit, loses the confirmation and retries. The customer has $950 instead of $975.

**0:18 · One Payment**
The original version treats each attempt as a fresh debit. Restoring the stable payment key fixes this $25 case.

**0:24 · The Boundary**
At $500.01, even the old key fails. The retry checks the remaining balance before recognizing the first debit.

**0:31 · Reconcile**
The repair checks the payment identity first. Even at the full balance it confirms the payment with one debit.

**0:37 · Trace Impact**
A shared validator touches payment creation and settlement. Overlapping paths count each requirement once.

**0:44 · Choose A Test**
With one slot, an inclusive balance change points to the exact-balance check. Other critical risks stay visible.

**0:51 · Measure AI**
On 20 synthetic changes, adding local Qwen to the rules found no additional defects. The model cannot approve a release.

**0:57 · Human Review**
In a practice PR the reviewer places a hold on SET-104 and specifies the evidence needed to revisit it.

**1:05 · Partial Repair**
Three cases still fail. The previous hold remains visible and this revision has no approval.

**1:12 · New Evidence**
All ten checks pass on the corrected revision. The system records SET-104 as resolved and waits for a fresh decision.

**1:19 · Decision Log**
A person approves this specific practice revision. The evidence, rationale and history remain available. Nothing deploys.
