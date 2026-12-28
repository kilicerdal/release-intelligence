# Release Intelligence walkthrough

[Archived recording](../docs/MEDIA.md#release-intelligence)

Times are approximate. The recording uses the local production build with an isolated database restore.

**0:05 · The Question**
CI is green. Three of the four affected requirements have direct evidence. One critical behavior is still untested.

**0:13 · The Change**
The provider key now includes an attempt number. After a lost confirmation, the next request could look like a new debit.

**0:22 · The Gap**
Four passing tests call the settlement endpoint. Three reach the changed line. None retries a payment after a timeout.

**0:30 · The Distinction**
The existing replay test gets two successful responses. The second call exits before line 13. It never loses a confirmation.

**0:39 · The Evidence**
The original screenshot shows $975 after one $25 payment. The browser checks the stored file’s SHA-256 before showing it.

**0:47 · Local AI**
Qwen selected a timeout test from four choices. The validator checked the requirement, changed line and scenario before showing it.

**0:56 · The Experiment**
A separate diagnostic runs that missing test. It expected $975 and found $950. The original green run is preserved.

**1:05 · The Signal**
The same payment received a 504 followed by a 200. Both attempts executed the key assignment. A product defect is the leading explanation.

**1:14 · Human Review**
A reviewer records a hold and explains the release condition. The model has no approval or deployment permission.

**1:22 · Audit Trail**
The decision stays tied to its run, open findings, policy and evidence manifest. This walkthrough uses a disposable database copy.

**1:30 · Second Project**
A second project imports a pricing change. Tests at 500 and 501 grams cover both sides of the shipping threshold.

**1:37 · Evaluation**
On 28 authored cases the rules caught all labeled risks. The failure investigator identified seven of nine expected categories.

**1:46 · Model Check**
Qwen Coder passed validation on six of eight recommendations. Qwen passed twice. Unsupported selections were withheld.

**1:54 · Tradeoffs**
On 30 executable variants, the rules flagged 14 of 15 defective candidates. Ten safe candidates also needed review. AI and rules tied.

**2:03 · Limitations**
The investigator reports uncertainty when the evidence is ambiguous. Inspect the disagreement and export the full dataset to reproduce it.

**2:12 · The Decision**
A green build alone was not enough. The team can now explain exactly what failed and what has to change before release.
