# Would you release a change with nine passing checks?

**Erdal Kilic · Independent quality engineering project**  
[In one minute · archive](MEDIA.md#release-intelligence-60s) · [Read the transcript](../showcase/Release-Intelligence-60s.md) · [Reproduce the investigation](../README.md#try-it-locally)

A payment service can commit a debit before the caller sees confirmation. If the confirmation times out, retrying seems reasonable. My question was whether a reviewer could tell, from the available test evidence, if that retry would move money twice.

I built Northstar as a fictional provider so the behavior can be changed, replayed and measured without customer data. The two investigations below use different synthetic changes and the same $25 payment.

## 1. Find the behavior that escaped CI

The [previous implementation](../demo/settlement.before) uses the transfer ID as its debit key. The [candidate](../bank/settlement.py) adds the attempt number. Two requests for the same transfer now have different keys.

| Evidence in the simulated PR | What a reviewer can conclude |
| --- | --- |
| Six API tests and three browser journeys pass | The exercised examples still work |
| Four tests call settlement and three reach the changed line | The suite executes the new key calculation |
| No test covers a retry after a committed debit loses confirmation | SET-104 remains open. The reviewer lacks evidence that the payment settles once |

The dashboard reports **Needs review** before the defect is demonstrated. That distinction matters. Missing coverage identifies a question. A failing observation answers it.

The [diagnostic test](../tests/probe_timeout.py) starts with $1,000, forces the first response to time out, then retries. The account ends at $950. I keep this test separate from the original nine checks so a reviewer can reconstruct what the initial evidence actually established.

## 2. Challenge a plausible repair

Restoring the original key prevents a duplicate posting in the $25 scenario. At $500.01, however, the remaining $499.99 cannot cover a second payment. Checking available funds before recognizing an existing posting can reject the retry. The repair must reconcile the earlier transfer before deciding whether another debit is affordable.

[Inspect the three versions](../assurance/replay.py) · [See the original assessment](../showcase/assessment-v4.1.png)

## 3. Test the assertion itself

Case 8 in the separate AI study loses two confirmations. One debit ID survives. A test that checks the receipt and counts postings still misses the incorrect balance.

| Case 8 replay | Candidate | Repair | Fault reintroduced |
| --- | --- | --- | --- |
| Omit the final balance check | Incomplete | Incomplete | Incomplete |
| Require $975 after the payment | Fails | Passes | Fails |

The second failure is important. It shows that the chosen assertion reacts when the fault returns. Try it in [Test replay](http://127.0.0.1:3000/lab#replay/8) after starting the demo.

## Three engineering decisions

**Keep the release policy deterministic.** The [assessment](../intelligence.py) distinguishes evidence that is unusable from evidence that exposes a coverage gap. A model can suggest the next test. A person records the decision and rationale. This limits automation and makes the reason for a hold inspectable.

**Measure the suggestion and its justification separately.** The smaller local model selected the useful test for case 8. The rules earned more discoveries overall. In case 14 the larger model chose a revealing test but cited an unrelated line. The [study audit](STUDY_V41.md) explains the scoring asymmetry, the 20 previously inspected inputs and the limits of this comparison.

**Keep the review tied to its inputs.** Historical evidence stays associated with the original run. A changed policy snapshot, an inconsistent record or a newer candidate can prevent a decision. This adds storage and validation work. It also prevents yesterday’s approval from silently carrying over to a different change. See the [decision regressions](../tests/test_decisions41.py).

## What I would validate next

I would run the [hosted PR exercise](GITHUB_DEMO.md) and ask an independent reviewer to decide using only the provided evidence. The current results demonstrate repeatable behavior on controlled fixtures. They do not measure incident prevention, time saved in a production team or general model accuracy.
