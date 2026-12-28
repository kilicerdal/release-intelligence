# Nine tests passed. A $25 payment cost $50.

**Erdal Kilic · Independent SDET project · Release Intelligence v5.1**

[Five-minute walkthrough](INTERVIEW.md) · [Open the simulator locally](http://127.0.0.1:3000/studio#simulator) · [Inspect the diagnostic](../tests/probe_timeout.py)

I built a fictional payment service to investigate a deceptively simple release question. If the build passes, can I show which customer behaviors the tests actually verified? I wanted a reviewer to spot a missing assertion before seeing the result of the diagnostic that would expose the defect.

## My first decision was to hold the release

In Northstar's simulated pull request, the [candidate](../bank/settlement.py) adds the attempt number to a transfer's debit key. Six API checks and three browser journeys pass. Four checks call settlement and three execute the changed line. None loses a confirmation after committing a debit and retries the same transfer.

A line hit tells me the key calculation ran. Requirement SET-104 asks whether one payment moves money just once. I mapped the requirement to a sequence of events and assertions. Release Intelligence reports **Needs review** because that sequence is missing.

I kept the [timeout probe](../tests/probe_timeout.py) separate from the original run. Otherwise the reviewer would see the failure before deciding whether the nine passing checks justified release. In the probe, a $1,000 account falls to $975, the response times out, and a second attempt posts another debit. The service returns success with **$950** remaining.

## The first repair failed one cent above the boundary

I restored a [stable transfer key](../bank/previous.py). The $25 retry passed. The order of two operations still mattered. If I check available funds before looking for an existing debit, I can reject a payment that already settled.

| Payment from $1,000 | Candidate | Stable key alone | Reconcile first |
| --- | --- | --- | --- |
| $25.00 | $950, two debits | $975, settled | $975, settled |
| $500.00 | $0, two debits | $500, settled | $500, settled |
| $500.01 | $499.99, rejected | $499.99, rejected | $499.99, settled |

At exactly half the opening balance the remaining funds cover the retry. One cent later they do not. A receipt-only check misses the duplicate debit. A balance-only check misses the rejected confirmation. **My regression requires the debit count, final balance and receipt together.**

[![The boundary case in the five-minute walkthrough](../showcase/briefing-v51.png)](http://127.0.0.1:3000/briefing#retry)

The [complete repair](../bank/repaired.py) recognizes an existing transfer before checking funds. The [parity test](../tests/test_studio.py) checks the browser simulation against the Python implementations. The model assumes serialized access. A real ledger would need transaction-level enforcement and tests for concurrent retries and crash recovery.

## The same problem appeared in my CI workflow

My own workflow could finish green even when the candidate archive was missing at upload. That undermined the project's central claim. I changed [the workflow](../.github/workflows/evidence.yml) to reject missing evidence, and the [handoff check](../scripts/ci_evidence.py) now verifies the original bytes, tested checkout, run, attempt, collection window and test contents. [Negative tests](../tests/test_ci_evidence.py) exercise swapped and incomplete records. A valid ZIP can still contain a coverage gap.

I also reviewed a [public PR in a separate project](PUBLIC_REVIEW.md). Two jobs succeeded, but the saved metadata could not identify the tested checkout and relevant assertions. That case remains **Insufficient evidence**. A reviewer can distinguish missing proof about the build from a specific gap in a trustworthy report.

## What changed my mind about AI

A good-looking answer can cite the wrong attempt. In [case R01](../evaluation/adversarial/registration.json), the previous attempt checked the balance. The current attempt displayed the right number without asserting it. Qwen Coder 3B endorsed the result twice and cited the earlier attempt. The 27B follow-up identified the current record and requested the missing assertion.

Across [six paired cases](ADVERSARIAL.md), the smaller model made four exact choices in twelve attempts and supported all eight packets that warranted caution. The larger follow-up matched all twelve. Its original structured-output attempt returned HTTP 501 before answering, so I recorded a separate prompt-only run. Neither model's exact score changed between advice conditions. That limits what I can conclude about the effect of advice.

The application lets a model suggest a test. The [release policy](../intelligence.py) evaluates evidence, and a person records a decision. This separation still works offline if a model fails or is unavailable.

## Measuring a fix after seeing the answers

The [first compatibility check](INDEPENDENT.md) flagged all 186 public examples. It caught every break by raising an alarm on every compatible change too. I kept the original outcomes, then checked each possible value from a finite sender against the receiving schema. Requests and responses require opposite directions. The corrected checker identified all 102 breaks directly and cleared 84 compatible changes.

That measured a repair on disclosed cases. For the next question, I froze the checker and used a new [courier API study](CONTRACT_STUDY.md). The scoring rules and answers were recorded first. All 24 breaks and 24 compatible changes matched. Eight separate unsupported cases stayed in review. The team controlled the study locally, so external replication is still valuable.

## What I would ship

I would hold the original payment change. For the repaired version I would ask for the retry assertions on the exact revision, inspect the archived result, then record the scope and rationale for the decision. The evidence here covers controlled examples. I have no production estimate of incidents prevented, engineering hours saved or general model accuracy.

[Reproduce the checks](VERIFY.md) · [Inspect the trade-offs](decisions/README.md) · [Earlier case 8 investigation](CASE_STUDY_V41.md)
