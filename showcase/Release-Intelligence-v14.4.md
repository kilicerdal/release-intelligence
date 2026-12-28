# Release Intelligence · Would you ship this build?

[Watch the film](Release-Intelligence-v14.4.mp4) · 02:00 · Silent · Synthetic cases · [Evidence](../docs/V144.md)

## 00:00 · Would you ship this build?

A customer spends $1.05. Two green tests miss the exact price that changes a rebate.

Purchase · 10% rebate. $1.04 · Pass. $1.05 · Untested. $1.06 · Pass.

## 00:08 · A rounding rule changed.

The contract rounds half a cent up. The proposed code rounds to the nearest even cent.

Rebate.java · 4fa02f0e. Purchase · $1.05. 10% rebate · 10.5¢. Half even · 10¢. Half up · 11¢.

## 00:16 · A passing test checked nothing.

I ran a third test that printed the result without checking it. The receipt shows the wrong amount.

Assertion removed. Tests passed · 3 of 3. Observed · 10¢. Expected · 11¢. Assertion · Missing.

## 00:24 · Trace the same revision.

In the architecture view, add the assertion. The program stays fixed while the suite exposes the defect.

The architecture panel shows a failed rounding check with 11 cents expected and 10 cents observed.

## 00:32 · Keep the test. Fix the code.

The same assertion passes on the original, fails on the change and passes after repair. I also checked 10,001 purchase amounts.

Incorrect rebates · $0 to $100. Original · 0. Proposed · 500. Repaired · 0.

## 00:40 · Can you trust the report?

A contradictory test count or an unreadable screenshot leaves the reviewer without dependable evidence.

Evidence intake · Examples. Consistent results · Accept. Conflicting counts · Reject. PNG header only · Reject.

## 00:48 · Both builds passed.

At 500 grams, the price and the test expectation moved together. Cross the programs and tests to expose a $3 overcharge.

Program × test suite. Original × original · 3 / 3. Original × edited · 2 / 3. Changed × original · 2 / 3. Changed × edited · 3 / 3.

## 00:56 · The first fix went too far.

Adding 501 grams to the suite exposed a new undercharge. One gram changed the release decision.

501 grams · Same program. Required · $8.00. Observed · $5.00. Shortfall · $3.00.

## 01:04 · Two refunds. One payment.

Wallet takes $60. Portal waits, then takes $50 using its earlier approval. The lock alone cannot protect the balance.

Recorded transactions · Wallet first. Opening balance · $100. Wallet writes · $40 left. Portal resumes · −$10 left.

## 01:12 · Check the balance at write time.

A guarded update refuses the overpayment. Roll back Wallet instead and Portal can take its full $50.

Compare final balances. Original update · −$10. Guarded update · $40. Wallet rolls back · $50.

## 01:20 · Three confident mistakes.

On one parking receipt the program and test agreed. Qwen approved the wrong charge in all three prompts with 100% confidence.

P11 · 84 minutes. Program and test · $2.34. 15 minutes free · 69 min billed. 5 periods × 46¢ · $2.30.

## 01:28 · Freeze the answers first.

I kept the scoring key out of the prompts and retained each first reply. This separate study used four synthetic billing rules.

120 new receipts · Correct decisions. Program equals test · 100/120. Qwen 3.5 27B · 102/120. Rule calculation · 120/120.

## 01:36 · Which mistakes matter?

All 18 errors were unsafe approvals at 100% stated confidence. In each, the program and the test shared the same error.

Qwen · 120 synthetic receipts. Unsafe approvals · 18. Unnecessary holds · 0. Invalid replies · 0. Correct decisions · 102.

## 01:44 · Make five release decisions.

Try the workshop. Review a missing check, a blocked writer and a proposed AI test. Keep your first choices when you retry.

The workshop opens with a choice between shipping the change and holding it for a tie case.

## 01:52 · What would change your call?

Print your reasoning. Name the missing evidence and the check that would change your decision. The release owner makes the call.

Release Intelligence · v14.4. Change · Trace it. Risk · Test it. Decision · Defend it.
