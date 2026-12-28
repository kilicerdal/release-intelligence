# Release Intelligence · When a passing test misses the problem

[Watch the demonstration](Release-Intelligence-v15.0.0.mp4) · 02:00 · Silent · [Study notes](../docs/DELIVERY15.md) · [Case study](Release-Intelligence-v15.0.0.pdf)

## 00:00 · Would you ship this build?

A Java change passes two tests. Before you approve it, check which price the tests skipped.

$1.04 and $1.06 passed. The $1.05 purchase was untested.

## 00:08 · One price tests the promise.

Ten percent of $1.05 is 10.5 cents. The written rule says to round that up to 11 cents.

The diff replaces the original calculation with half-even rounding. Both existing tests still pass.

## 00:16 · A printout can pass.

I kept the code fixed and changed the test. Printing 10 cents passed. Asserting 11 cents failed.

The tour shows three passing tests without the assertion. The stronger suite has one failure.

## 00:24 · Follow the failed check.

The policy names the required test. Maven reports what happened. The Python CLI blocks this change.

The failed JUnit check leads to BLOCK. The reviewer can keep the assertion and fix the code.

## 00:32 · Keep the same assertion.

I restored the rounding rule. The check now passes. A reviewer still needs to verify who ran it.

The repaired build has three passing tests. Mapped checks passed is a limited result, not release approval.

## 00:40 · How many prices were wrong?

I compared every whole-cent purchase from $0 to $100 with a separate calculation.

Across 10,001 values, 500 differed in the proposed change and zero differed after the repair.

## 00:48 · I typed $333.33. WebKit kept $25.

A late focus change interrupted the edit. I replayed the same payment and changed only the focus order.

Before the fix the panel takes focus last. After the fix the payment field keeps focus and the first debit leaves $666.67.

## 00:56 · Three replies go missing.

The faulty provider retries the charge. Compare both runs with the safe balance.

The three columns follow the first three requests. Three $333.33 debits leave $0.01 on the faulty build. The safe balance stays at $666.67.

## 01:04 · The fourth attempt tells us why.

The faulty build rejects a fourth $333.33 debit. The safe implementation debits just once and leaves $666.67.

Before the input fix four $25 debits left $900.00. Afterward the faulty balance is $0.01. The new amount reached the simulator. The retry bug remains.

## 01:12 · Can a button be ready too early?

Two hosted tests timed out. Delaying JavaScript reveals a possible explanation. The timeouts alone cannot prove it.

The earlier queue control is enabled before scripts attach. The repaired control stays disabled until ready. Both work after scripts load.

## 01:20 · Eight green proposals.

All 8 proposals lacked a tested merge. Two also lacked hosted image checks.

The archived Node runtime proposal is blocked for missing image evidence. Local checks are recorded separately.

## 01:28 · What did the run actually test?

The other six proposals need review. My new workflow tests the combined tree separately from the proposed branch.

The Maven Compiler proposal has a green head check. The recorded review still needs a merge run.

## 01:36 · Six replies. One disputed edit.

Five assistants returned usable answers. Four chose SAFE for edit seven. One chose a probe that missed it.

The comparison shows first replies to eight synthetic edits. The parser rejected one batch. This exercise does not rank the models.

## 01:44 · Certain, and still wrong.

Qwen gave 91 answers at 100% confidence. It got 73 right. It approved 18 shared mistakes.

The billing study contains 120 synthetic receipts. A separate check built from the generating rules got all 120 right.

## 01:52 · Which evidence would you trust?

Take the five-minute challenge. Decide, inspect the evidence and save your own review.

The opening screen offers the five decisions, a 60-second tour and the engineering portfolio. The portfolio connects the architecture, WebKit replay and AI results.
