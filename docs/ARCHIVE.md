# Earlier experiments and releases

[Current release guide](../README.md) · [Local release history](../CHANGELOG.md) · [Preserved inputs](../evaluation/history/README.md)

These studies answer different questions. Each count belongs to the named dataset and scoring rule. Older recordings show earlier interfaces and results.

## v5.0 · Two versions of the contract checker

- [First candidate](V5_VERIFICATION.md) · [Original trial and film · archive](MEDIA.md#release-intelligence-v5). The strict checker flagged all 186 examples.
- [Second candidate](V5_RC2_VERIFICATION.md) · [Updated film · archive](MEDIA.md#release-intelligence-v5-rc2). After inspecting the examples, the checker cleared all 84 compatible changes.
- [Rainline](TRIALS.md) compares the first replies of six participants on a separate eight-change task. Its scores concern test selection.

## v4 · Payment studies and test budgets

### Registered payment trial

We fixed the [protocol](../evaluation/arena/protocol.json) before generating 12 synthetic changes from six known risk families. Six changes contained a fault. With one test each, the ranked rules earned credit for **3 of 6** faults. Qwen 2.5 Coder 3B and Qwen 3.5 27B each earned credit for **1 of 6**. These are small local trials with no independent blind review.

A different question produced a more useful result. Could a smaller suite detect the same faulty changes? [Two ranked tests per change](ARENA.md#regression-budget) found all six with **24 executions instead of 84**. They missed two additional failing probes. I would use the smaller suite for early feedback and keep the full release gate.

[Run details and source fingerprints](ARENA.md) · [Executed results](http://127.0.0.1:3000/arena#budget) · [Reliability history](http://127.0.0.1:3000/arena#history)

### Earlier 28-case study

The rules and two local Ollama models each had one test choice per synthetic change. Of 28 changes, 14 contained seeded defects and the available tests could expose 11. Twenty cases had already been inspected. **The v4.1 replay reused the saved responses and made zero new model requests.**

| First test selected by | Defects exposed | Credited discoveries | Case 8 |
| --- | ---: | ---: | --- |
| Deterministic rules | 9/14 | 9/14 | Missed |
| Qwen2.5 Coder 3B | 3/14 | 3/14 | Found |
| Qwen3.5 27B | 4/14 | 3/14 | Missed |

**Why 4 exposed and 3 credited?** A separate local replay checked what each selected test would catch. Credit also required an eligible suggestion. The rules could choose by priority alone, while models had to cite a relevant changed line. In [case 14](STUDY_V41.md#why-selection-citation-and-discovery-are-separate), the 27B model chose a test that revealed a balance mismatch but cited an unrelated line.

Only the smaller model selected the test that caught the missing $25 in case 8. The rules exposed more defects overall. This small study supports testing suggestions before acting on them. It cannot establish a general accuracy or productivity advantage.

**ChatGPT, Claude, GitHub Copilot and Codex** support manual review through synthetic packets and validated imports. No hosted provider was called in the study. You can run the entire demonstration without model downloads, API keys, paid AI calls or cloud infrastructure.

[Compare citations and executed results](STUDY_V41.md) · [Study screenshot](../showcase/study-v4.1.png) · [Original data](../evaluation/v4/metrics.json) · [Corrected controls](../evaluation/v4.1/replay.json)

## The original green build

[The earlier case study · archive](MEDIA.md#release-intelligence-v2) · [Transcript](../showcase/Release-Intelligence-v2.md) · [Inspect the evidence](../showcase/settlement-evidence.json) · [v2 verification](V2_VERIFICATION.md)

A $25 payment leaves a $1,000 account. The provider commits the debit, but its confirmation times out. The next attempt uses a different key. Does the customer still have $975?

In this fictional pull request, **all nine candidate tests pass**. Four call the settlement endpoint. Three execute the changed line. None checks what happens when the same payment is retried after a lost confirmation. Release Intelligence flags the gap. A separate diagnostic reproduces a $950 balance.

Restoring the previous payment key brings the balance back to $975. That repair looks convincing until the payment exceeds half the account balance. At $500.01 the debit commits and the next attempt rejects the payment. The repaired provider recognizes that the debit already exists before checking funds for a new one.

![Settlement workbench comparing a duplicate debit, the previous key and a complete repair](../showcase/workbench-v2.png)

| Same ten API scenarios | Passed | What remains |
| --- | ---: | --- |
| Original candidate | 4 | Duplicate debits and unconfirmed payments |
| Previous stable payment key | 7 | Three high-value retries remain unconfirmed |
| Reconciled payment | 10 | Human review of the tested scope |

[Follow the full investigation](V2.md) · [Original green-build recording · archive](MEDIA.md#release-intelligence) · [Architecture and results](V2_VERIFICATION.md)

## What the evidence says

The earlier v2 selection experiment used one test slot for each of 20 fictional changes. Ten had defects. Nine were detectable with the offered tests. The change-aware ranker exposed seven, Qwen alone exposed one, and Qwen with fallback exposed seven. The ranker remains experimental. The model cannot change an assessment. [Full protocol and limitations](V2_VERIFICATION.md)

### Original baseline

| Exercise | Result |
| --- | --- |
| 28 authored fixtures | 18/18 labeled risks flagged, 5/5 safe cases cleared, 5/5 incomplete cases withheld |
| Failure investigation | 7/9 expected categories matched. Two causes remained unknown |
| Local recommendation validation | Qwen Coder 6/8 accepted, Qwen 2/8 accepted |
| 30 executable variants | CI caught 8/15 defects. The rules flagged 14/15 and referred 10/15 safe candidates for review |
| First additional test | Rules and Qwen Coder each found a defect on 2/16 eligible candidates |

The second exercise exposed an exact-balance boundary that both CI and the rules missed. These small, related synthetic cases do not establish an AI advantage or production accuracy. [Methods, source data and limitations](EVALUATION.md)

[Earlier 60-second film · archive](MEDIA.md#release-intelligence-60s) · [Case study](CASE_STUDY_V41.md) · [v4.1 review](V41_VERIFICATION.md) · [v4.2 review](V42_VERIFICATION.md)

[Original phases](ROADMAP.md) · [Verification](VERIFICATION.md) · [Version roadmap](VERSION_ROADMAP.md) · [Phases 11–20](V2.md) · [Phase 21–40 proposal](ai-roadmap/ROADMAP.md) · [v4.0 verification](V4_VERIFICATION.md)
