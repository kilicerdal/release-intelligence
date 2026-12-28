# Release Intelligence walkthrough

[Archived recording](../docs/MEDIA.md#release-intelligence-v4)

A silent recording of a local production build. The study and database drills are recorded evidence. The replay, rollout simulation and practice decision run during the walkthrough.

**0:05 · The Question**
A $25 payment should leave $975. The bank reports one debit and a successful receipt, but the customer has only $950.

**0:14 · The Green Build**
Start with the original change. All nine checks passed. Three reached the changed code. None retried a payment after losing confirmation.

**0:23 · A Partial Repair**
Reusing the payment key prevents the second debit. The $25 test now passes. Would you accept this fix?

**0:31 · The Boundary**
At $500.01 the stable key still fails. The service checks the remaining balance too early. The complete repair reconciles the previous debit first.

**0:40 · Another Change**
Now test a harder variant. Two settings changed. Should we replay a completed payment or lose two confirmations on the same payment?

**0:49 · Blind Review**
The answers are sealed. Equivalent choices appear together. Read the cited lines and choose before seeing which model proposed each test.

**0:58 · Disagreement**
The smaller Qwen model picked the revealing test. The larger model and the rules both picked a completed replay. Their agreement missed the fault.

**1:07 · The Witness**
Two timeouts followed by success leave the wrong balance. The replay with two successful responses passes. The event order matters.

**1:16 · Weak Evidence**
Turn off the balance assertion. Every remaining check passes, including the number of debits. The lab still refuses to call the evidence complete.

**1:26 · Reproduction**
Restore the assertion and run three fresh accounts. The candidate fails. The repair passes. Reintroducing the fault breaks the test again.

**1:35 · Regression**
A reviewed template produces Java REST Assured, Playwright or pytest source. Only the restricted payment scenario runs automatically.

**1:45 · A Second Case**
In an earlier four-case pilot the larger model spotted an overdraft risk the rules missed. Its prompt was different. Keep the two experiments separate.

**1:54 · The Benchmark**
Across 28 synthetic changes, the rules found 9 of 14 defects. Each model found 3. The evidence supports keeping the rules in charge of assessment.

**2:04 · Crash Recovery**
A real worker exits after a committed debit. PostgreSQL retains the posting. A fresh worker reconciles it, and delayed events cannot undo settlement.

**2:13 · Test The Tests**
Six Python faults were exposed by generated scenarios. Nine Java receipt mutations were also detected. These results cover the selected behaviors only.

**2:23 · Trade-Offs**
A 24-hour freshness rule adds two unnecessary holds and misses the same three defects. These decisions are simulated on identical evidence.

**2:32 · After Rollout**
The simulated rollout exposes the missed balance mismatch. A successful HTTP receipt cannot establish that the money moved correctly.

**2:41 · Human Decision**
The reviewer chooses a hold and records the financial impact. A fresh replay must match the evidence before a practice receipt can be issued.

**2:50 · The Record**
The receipt includes the reviewer, rationale and exact test evidence. No deployment takes place. A person owns the release decision.
